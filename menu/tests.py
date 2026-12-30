import io
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Category, MenuItem, Order, OrderItem, Promotion, Table


_test_media = tempfile.TemporaryDirectory()
_media_override = override_settings(MEDIA_ROOT=_test_media.name)


def setUpModule():
	_media_override.enable()


def tearDownModule():
	_media_override.disable()
	_test_media.cleanup()


class LandingPageTests(TestCase):
	def test_root_renders_public_website(self):
		response = self.client.get(reverse("index"))

		self.assertEqual(response.status_code, 200)
		self.assertTemplateUsed(response, "menu/index.html")
		self.assertContains(response, "Burger Bills")
		self.assertContains(response, "scan your table's QR code")

	def test_root_has_no_staff_admin_or_customer_links(self):
		response = self.client.get(reverse("index"))

		self.assertNotContains(response, 'href="/staff/')
		self.assertNotContains(response, 'href="/admin/')
		self.assertNotContains(response, 'href="/table/')

	def test_root_shows_every_menu_category_with_available_items(self):
		deals = Category.objects.create(name="New & Hot Deals", order=0)
		combos = Category.objects.create(name="Combos", order=1)
		meals = Category.objects.create(name="Meal", order=2)
		burgers = Category.objects.create(name="Burgers", order=3)
		drinks = Category.objects.create(name="Cold Drinks", order=4)
		Category.objects.create(name="Empty Category", order=5)
		MenuItem.objects.create(category=deals, name="Fiafia Meal", description="Deal", price="17.00")
		MenuItem.objects.create(category=combos, name="Share Box", description="Box", price="140.00")
		MenuItem.objects.create(
			category=meals, name="Fish & Chips", description="Meal", price="15.50",
			has_sizes=True, size_small_price="15.50", size_large_price="17.50",
		)
		MenuItem.objects.create(category=meals, name="Sold Out Meal", description="Meal", price="9.00", is_available=False)
		MenuItem.objects.create(category=burgers, name="Plain Burger", description="Burger", price="8.00")
		MenuItem.objects.create(category=drinks, name="Lemonade", description="Cold", price="4.00")

		response = self.client.get(reverse("index"))

		self.assertContains(response, "Fiafia Meal")
		self.assertContains(response, "Share Box")
		self.assertContains(response, "Fish &amp; Chips")
		self.assertContains(response, "$17.50")
		self.assertContains(response, "Plain Burger")
		self.assertContains(response, "Lemonade")
		self.assertNotContains(response, "Sold Out Meal")
		self.assertNotContains(response, "Empty Category")
		sections = response.context["menu_sections"]
		self.assertEqual(
			[section["key"] for section in sections],
			["hot-deals", "combos", "meals", "burgers", "cold-drinks"],
		)
		self.assertEqual(sections[3]["icon"], "fa-burger")
		self.assertEqual(sections[4]["label"], "Cold Drinks")
		self.assertEqual(sections[4]["icon"], "fa-glass-water")

		menu_page = self.client.get(reverse("menu"))
		self.assertEqual(menu_page.context["menu_sections"], sections)
		for text in ("Fiafia Meal", "Share Box", "Fish &amp; Chips", "$17.50", "Plain Burger", "Lemonade"):
			self.assertContains(menu_page, text)
		self.assertNotContains(menu_page, "Sold Out Meal")

	def test_menu_page_is_linked_from_every_public_page(self):
		for name in ("index", "menu", "about", "location", "how_to_order"):
			with self.subTest(page=name):
				self.assertContains(self.client.get(reverse(name)), f'href="{reverse("menu")}"')

	def test_menu_page_without_items(self):
		self.assertContains(self.client.get(reverse("menu")), "Menu coming soon.")


class OrderItemTests(TestCase):
	def test_string_representation_handles_deleted_menu_item(self):
		order_item = OrderItem(quantity=2, menu_item=None)

		self.assertEqual(str(order_item), "2x Deleted menu item")


class TableQrCodeTests(TestCase):
	def test_direct_table_url_is_rejected_without_qr_token(self):
		table = Table.objects.create(number=102)

		response = self.client.get(reverse("table_menu", args=[table.number]))

		self.assertEqual(response.status_code, 404)

	def test_qr_token_grants_table_session_access(self):
		table = Table.objects.create(number=103)

		response = self.client.get(
			reverse("table_menu", args=[table.number]),
			{"access": str(table.qr_access_token)},
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(self.client.session["qr_table_number"], table.number)
		self.assertEqual(
			self.client.get(reverse("current_order_items", args=[table.number])).status_code,
			200,
		)

	def test_qr_menu_url_contains_unpredictable_table_token(self):
		table = Table.objects.create(number=104)

		self.assertEqual(
			table.get_qr_menu_url(),
			f"https://burgerbills.ws/table/104/menu/?access={table.qr_access_token}",
		)

	def test_request_recreates_qr_code_when_image_was_deleted(self):
		with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
			table = Table.objects.create(number=100)
			qr_code_name = table.qr_code.name
			table.qr_code.storage.delete(qr_code_name)

			self.assertFalse(table.qr_code.storage.exists(qr_code_name))

			response = self.client.get(reverse("table_qr_code", args=[table.number]))

			self.assertEqual(response.status_code, 200)
			self.assertEqual(response["Content-Type"], "image/png")
			self.assertTrue(table.qr_code.storage.exists(qr_code_name))
			response.close()

	def test_regeneration_reuses_table_qr_filename(self):
		table = Table.objects.create(number=101)
		qr_code_name = table.qr_code.name

		table.qr_code = None
		table.save()

		self.assertEqual(table.qr_code.name, qr_code_name)

	def test_regeneration_command_replaces_existing_qr_code(self):
		table = Table.objects.create(number=105)
		qr_code_name = table.qr_code.name
		table.qr_code.storage.delete(qr_code_name)
		table.qr_code.storage.save(qr_code_name, ContentFile(b"stale QR code"))

		call_command("regenerate_qr_codes", verbosity=0)
		table.refresh_from_db()

		self.assertEqual(table.qr_code.name, qr_code_name)
		with table.qr_code.open("rb") as qr_code_file:
			self.assertEqual(qr_code_file.read(8), b"\x89PNG\r\n\x1a\n")


class OrderAdminTests(TestCase):
	def test_bulk_delete_handles_order_item_with_deleted_menu_item(self):
		admin_user = get_user_model().objects.create_superuser(
			username="admin",
			email="admin@example.com",
			password="password",
		)
		table = Table.objects.create(number=99)
		order = Order.objects.create(order_number="ORD-DELETE-TEST", table=table)
		OrderItem.objects.create(
			order=order,
			menu_item=None,
			quantity=1,
			unit_price="9.99",
		)
		self.client.force_login(admin_user)

		response = self.client.post(
			reverse("admin:menu_order_changelist"),
			{
				"action": "delete_selected",
				"_selected_action": [str(order.pk)],
				"post": "yes",
			},
		)

		self.assertRedirects(response, reverse("admin:menu_order_changelist"))
		self.assertFalse(Order.objects.filter(pk=order.pk).exists())


class StaffOrderReceiptTests(TestCase):
	def setUp(self):
		self.table = Table.objects.create(number=96)
		self.order = Order.objects.create(
			order_number="ORD-STAFF-RECEIPT",
			table=self.table,
			total_amount="12.00",
		)

	def test_staff_can_view_order_receipt(self):
		staff_user = get_user_model().objects.create_user(
			username="staff-receipt",
			password="password",
			is_staff=True,
		)
		self.client.force_login(staff_user)

		response = self.client.get(reverse("staff_order_receipt", args=[self.order.pk]))

		self.assertEqual(response.status_code, 200)
		self.assertTemplateUsed(response, "menu/receipt.html")
		self.assertContains(response, self.order.order_number)
		self.assertContains(response, f'href="{reverse("all_orders")}"')

	def test_non_staff_cannot_view_order_receipt(self):
		customer = get_user_model().objects.create_user(
			username="customer-receipt",
			password="password",
		)
		self.client.force_login(customer)

		response = self.client.get(reverse("staff_order_receipt", args=[self.order.pk]))

		self.assertRedirects(response, reverse("staff_login"))


class LogoutTests(TestCase):
	def test_refresh_only_runs_on_authenticated_staff_panel(self):
		login_response = self.client.get(reverse("staff_login"))

		self.assertNotContains(login_response, "location.reload()")

		staff_user = get_user_model().objects.create_user(
			username="staff-refresh",
			password="password",
			is_staff=True,
		)
		self.client.force_login(staff_user)

		panel_response = self.client.get(reverse("staff_panel"))

		self.assertContains(
			panel_response,
			"setTimeout(() => location.reload(), 5000)",
		)

	def test_staff_logout_clears_session_and_returns_to_staff_login(self):
		staff_user = get_user_model().objects.create_user(
			username="staff-logout",
			password="password",
			is_staff=True,
		)
		self.client.force_login(staff_user)

		panel_response = self.client.get(reverse("staff_panel"))
		self.assertContains(panel_response, f'href="{reverse("staff_logout")}"')
		self.assertNotContains(panel_response, 'href="/admin/logout/"')

		response = self.client.get(reverse("staff_logout"))

		self.assertRedirects(response, reverse("staff_login"))
		self.assertNotIn("_auth_user_id", self.client.session)

	def test_manager_logout_clears_session_and_returns_to_manager_login(self):
		manager = get_user_model().objects.create_superuser(
			username="manager-logout",
			email="manager@example.com",
			password="password",
		)
		self.client.force_login(manager)

		panel_response = self.client.get(reverse("manager_panel"))
		self.assertContains(panel_response, f'href="{reverse("manager_logout")}"')

		response = self.client.get(reverse("manager_logout"))

		self.assertRedirects(response, reverse("manager_login"))
		self.assertNotIn("_auth_user_id", self.client.session)


class MarqueeSettingsTests(TestCase):
	def test_customer_menu_uses_configured_marquee(self):
		from .models import MarqueeSettings

		settings = MarqueeSettings.load()
		settings.customer_message = "Customer special: free fries today"
		settings.save()
		table = Table.objects.create(number=94)

		response = self.client.get(
			reverse("table_menu", args=[table.number]),
			{"access": str(table.qr_access_token)},
		)

		self.assertContains(response, settings.customer_message, count=2)

	def test_staff_panel_uses_configured_marquee(self):
		from .models import MarqueeSettings

		settings = MarqueeSettings.load()
		settings.staff_message = "Staff reminder: check pickup orders"
		settings.save()
		staff_user = get_user_model().objects.create_user(
			username="staff-marquee",
			password="password",
			is_staff=True,
		)
		self.client.force_login(staff_user)

		response = self.client.get(reverse("staff_panel"))

		self.assertContains(response, settings.staff_message)

	def test_marquee_settings_are_available_in_admin(self):
		from django.contrib import admin
		from .models import MarqueeSettings

		self.assertIn(MarqueeSettings, admin.site._registry)


class CancelOrderItemTests(TestCase):
	def test_cancel_item_updates_total_and_deletes_empty_order(self):
		table = Table.objects.create(number=98)
		order = Order.objects.create(
			order_number="ORD-CANCEL-TEST",
			table=table,
			total_amount="25.00",
		)
		first_item = OrderItem.objects.create(
			order=order,
			menu_item=None,
			quantity=1,
			unit_price="10.00",
		)
		second_item = OrderItem.objects.create(
			order=order,
			menu_item=None,
			quantity=1,
			unit_price="15.00",
		)
		self.client.get(
			reverse("table_menu", args=[table.number]),
			{"access": str(table.qr_access_token)},
		)

		response = self.client.post(
			reverse("remove_from_cart", args=[table.number, first_item.pk]),
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["total_amount"], "15.00")
		self.assertFalse(OrderItem.objects.filter(pk=first_item.pk).exists())

		response = self.client.post(
			reverse("remove_from_cart", args=[table.number, second_item.pk]),
		)

		self.assertTrue(response.json()["order_deleted"])
		self.assertFalse(Order.objects.filter(pk=order.pk).exists())


class CheckoutTests(TestCase):
	def test_checkout_confirms_order_and_links_to_status(self):
		table = Table.objects.create(number=97)
		order = Order.objects.create(order_number="ORD-CHECKOUT-TEST", table=table)
		OrderItem.objects.create(
			order=order,
			menu_item=None,
			quantity=1,
			unit_price="12.00",
		)
		self.client.get(
			reverse("table_menu", args=[table.number]),
			{"access": str(table.qr_access_token)},
		)

		response = self.client.get(reverse("checkout", args=[table.number]))

		order.refresh_from_db()
		self.assertEqual(response.status_code, 200)
		self.assertEqual(order.status, "confirmed")
		self.assertContains(response, "Thank you for ordering")
		self.assertContains(
			response,
			reverse("order_status", args=[table.number, order.pk]),
		)


class OrderCompletionAlertTests(TestCase):
	def authorize_table(self, table):
		return self.client.get(
			reverse("table_menu", args=[table.number]),
			{"access": str(table.qr_access_token)},
		)

	def test_status_endpoint_returns_live_order_state(self):
		table = Table.objects.create(number=95)
		order = Order.objects.create(
			order_number="ORD-STATUS-TEST",
			table=table,
			status="ready",
		)
		self.authorize_table(table)

		response = self.client.get(
			reverse("order_status_data", args=[table.number, order.pk]),
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json(), {"status": "ready", "is_called": False})

	def test_completed_order_status_contains_customer_alert(self):
		table = Table.objects.create(number=96)
		order = Order.objects.create(
			order_number="ORD-COMPLETE-TEST",
			table=table,
			status="completed",
		)
		self.authorize_table(table)

		response = self.client.get(
			reverse("order_status", args=[table.number, order.pk]),
		)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'id="completion-alert"')
		self.assertContains(response, "Order complete!")
		self.assertContains(response, order.order_number)
		self.assertContains(response, "Collect your order now at the counter.")
		self.assertContains(response, "playCompletionChime")
		self.assertContains(response, "window.AudioContext || window.webkitAudioContext")
		self.assertContains(response, "window.setInterval(playCompletionChime, 1000)")
		self.assertContains(response, "window.clearInterval(completionChimeTimer)")
		self.assertContains(response, "let completionAudioContext = null")
		self.assertContains(response, "document.addEventListener('touchstart', unlockAlerts")
		self.assertContains(response, "if (!alertOverlay.hidden)")
		self.assertContains(response, "window.setTimeout(dismissAlert, 750)")

	def test_pending_order_refreshes_progress_and_checks_mobile_alerts(self):
		table = Table.objects.create(number=94)
		order = Order.objects.create(
			order_number="ORD-MOBILE-ALERT-TEST",
			table=table,
			status="preparing",
		)
		self.authorize_table(table)

		response = self.client.get(
			reverse("order_status", args=[table.number, order.pk]),
		)

		self.assertContains(response, reverse("order_status_data", args=[table.number, order.pk]))
		self.assertContains(response, "window.setInterval(pollOrderStatus, 5000)")
		self.assertContains(response, "updateProgress(data.status)")
		self.assertContains(response, 'data-order-status="ready"')
		self.assertContains(response, "stepIndex < currentIndex || orderIsCompleted")
		self.assertContains(response, "!orderIsCompleted && stepIndex === currentIndex")
		self.assertContains(response, "orderStatus === 'ready' || orderStatus === 'completed'")
		self.assertContains(response, "navigator.vibrate([400, 150, 400, 150, 600])")


class PayAtCounterWorkflowTests(TestCase):
	def setUp(self):
		self.table = Table.objects.create(number=93)
		self.order = Order.objects.create(order_number="ORD-PAY", table=self.table, total_amount="12.00")
		OrderItem.objects.create(order=self.order, menu_item=None, quantity=1, unit_price="12.00")
		self.staff = get_user_model().objects.create_superuser(username="cashier", password="password")

	def submit(self):
		self.client.get(reverse("table_menu", args=[self.table.number]), {"access": str(self.table.qr_access_token)})
		response = self.client.post(
			reverse("submit_order", args=[self.table.number]), "{}", content_type="application/json",
		)
		self.order.refresh_from_db()
		return response

	def set_status(self, status, url_name="staff_update_status"):
		response = self.client.post(
			reverse(url_name, args=[self.order.pk]), {"status": status}, content_type="application/json",
		)
		self.order.refresh_from_db()
		return response

	def pay(self):
		response = self.client.post(reverse("staff_mark_paid", args=[self.order.pk]))
		self.order.refresh_from_db()
		return response

	def alarm_ids(self, url_name):
		return [order["id"] for order in self.client.get(reverse(url_name)).json()["new_orders"]]

	def test_full_workflow(self):
		self.assertTrue(self.submit().json()["success"])
		self.assertEqual(self.order.status, "confirmed")
		status_url = reverse("order_status", args=[self.table.number, self.order.pk])
		self.assertContains(self.client.get(status_url), "Please come to the counter to pay $12.00.")

		self.client.force_login(self.staff)
		self.assertContains(self.client.get(reverse("staff_panel")), f"markPaid({self.order.pk}, this)")
		self.assertNotContains(self.client.get(reverse("kitchen_panel")), "ORD-PAY")
		self.assertEqual(self.alarm_ids("staff_new_orders"), [self.order.pk])
		self.assertEqual(self.alarm_ids("kitchen_new_orders"), [])

		self.assertEqual(self.pay().status_code, 200)
		self.assertEqual(self.order.status, "preparing")
		self.assertIsNotNone(self.order.paid_at)
		self.assertContains(self.client.get(status_url), "Payment received.")
		self.assertEqual(self.alarm_ids("staff_new_orders"), [])
		self.assertEqual(self.alarm_ids("kitchen_new_orders"), [self.order.pk])
		ready_button = f"updateOrderStatus({self.order.pk}, 'ready', this)"
		self.assertContains(self.client.get(reverse("staff_panel")), ready_button)
		self.assertContains(self.client.get(reverse("kitchen_panel")), ready_button)

		self.assertEqual(self.set_status("ready").status_code, 200)
		self.assertEqual(self.order.status, "ready")
		self.assertEqual(self.set_status("completed").status_code, 200)
		self.assertIsNotNone(self.order.completed_at)

	def test_unpaid_order_cannot_skip_payment(self):
		self.submit()
		self.client.force_login(self.staff)
		for url_name in ("staff_update_status", "update_order_status"):
			for status in ("preparing", "ready", "completed"):
				self.assertEqual(self.set_status(status, url_name).status_code, 409)
				self.assertEqual(self.order.status, "confirmed")
		self.assertEqual(self.set_status("cancelled").status_code, 200)
		self.assertEqual(self.pay().status_code, 409)
		self.assertEqual(self.order.status, "cancelled")

	def test_paying_twice_keeps_first_payment(self):
		self.submit()
		self.client.force_login(self.staff)
		self.pay()
		paid_at = self.order.paid_at
		self.assertEqual(self.pay().status_code, 409)
		self.assertEqual(self.order.paid_at, paid_at)

	def test_stale_change_does_not_overwrite_another_screen(self):
		self.submit()
		stale = Order.objects.get(pk=self.order.pk)
		self.assertTrue(self.order.move_to("cancelled"))
		self.assertFalse(stale.mark_paid())
		self.order.refresh_from_db()
		self.assertEqual(self.order.status, "cancelled")

	def test_customer_cannot_mark_paid(self):
		self.submit()
		self.pay()
		self.assertEqual(self.order.status, "confirmed")
		self.client.force_login(get_user_model().objects.create_user(username="guest", password="password"))
		self.assertEqual(self.pay().status_code, 403)
		self.assertEqual(self.order.status, "confirmed")


def _png(name="promo.png"):
	buffer = io.BytesIO()
	Image.new("RGB", (16, 10), "red").save(buffer, "PNG")
	return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _marketing_user(username="marketer"):
	user = get_user_model().objects.create_user(username=username, password="password")
	user.groups.add(Group.objects.get_or_create(name="Marketing")[0])
	return user


def _promotion(title, starts_in=timedelta(days=-1), ends_in=timedelta(days=1), **extra):
	now = timezone.now()
	return Promotion.objects.create(
		title=title,
		hero_image=_png(),
		starts_at=now + starts_in,
		ends_at=now + ends_in,
		**extra,
	)


class StaffAccessLevelTests(TestCase):
	def setUp(self):
		User = get_user_model()
		self.manager = User.objects.create_superuser(username="boss", password="password")
		self.client.force_login(self.manager)
		for role in ("cashier", "kitchen"):
			response = self.client.post(reverse("create_staff_user"), {
				"username": role, "password": "password", "role": role,
			})
			self.assertTrue(response.json()["success"])
		self.client.logout()
		self.cashier = User.objects.get(username="cashier")
		self.kitchen = User.objects.get(username="kitchen")
		self.table = Table.objects.create(number=92)

	def order(self, status):
		return Order.objects.create(order_number=f"ORD-{status}", table=self.table, status=status, total_amount="12.00")

	def set_status(self, order, status, url_name="staff_update_status"):
		return self.client.post(
			reverse(url_name, args=[order.pk]), {"status": status}, content_type="application/json",
		).status_code

	def test_login_opens_the_right_screen(self):
		for username, page in (("cashier", "staff_panel"), ("kitchen", "kitchen_panel")):
			response = self.client.post(reverse("staff_login"), {"username": username, "password": "password"})
			self.assertRedirects(response, reverse(page))
			self.client.logout()

	def test_signed_out_page_leads_to_login_then_own_screen(self):
		for username, title in (("cashier", "Cashier"), ("kitchen", "Kitchen")):
			for name in ("dashboard", "all_orders", "staff_panel", "kitchen_panel"):
				response = self.client.get(reverse(name))
				self.assertRedirects(response, f"{reverse('staff_login')}?next={reverse(name)}")
				response = self.client.post(
					response.url, {"username": username, "password": "password"}, follow=True,
				)
				self.assertContains(response, f"<h1>{title}</h1>")
				self.client.logout()

	def test_kitchen_only_opens_kitchen_screen(self):
		order = self.order("ready")
		self.client.force_login(self.kitchen)
		for name in ("staff_panel", "staff_reports", "staff_reports_export", "dashboard", "all_orders", "reports", "menu_management"):
			self.assertRedirects(self.client.get(reverse(name)), reverse("kitchen_panel"))
		self.assertRedirects(self.client.get(reverse("staff_order_receipt", args=[order.pk])), reverse("kitchen_panel"))
		self.assertEqual(self.client.get(reverse("staff_new_orders")).status_code, 403)
		self.assertEqual(self.client.get(reverse("all_orders_table")).status_code, 403)
		self.assertNotEqual(self.client.get("/admin/").status_code, 200)

		page = self.client.get(reverse("kitchen_panel"))
		for hidden in ("/dashboard/", "/staff/panel/", "/orders/", "/admin/", "$12.00", "'completed', this", "callCustomer(%d)" % order.pk):
			self.assertNotContains(page, hidden)

	def test_kitchen_can_only_move_paid_orders_between_preparing_and_ready(self):
		unpaid, paid = self.order("confirmed"), self.order("preparing")
		self.client.force_login(self.kitchen)
		self.assertEqual(self.client.post(reverse("staff_mark_paid", args=[unpaid.pk])).status_code, 403)
		self.assertEqual(self.set_status(unpaid, "ready"), 409)
		for url_name in ("staff_update_status", "update_order_status"):
			self.assertEqual(self.set_status(paid, "ready", url_name), 200)
			for status in ("completed", "cancelled"):
				self.assertEqual(self.set_status(paid, status, url_name), 403)
			self.assertEqual(self.set_status(paid, "preparing", url_name), 200)
		self.assertEqual(self.set_status(paid, "ready"), 200)
		self.assertEqual(self.client.post(reverse("staff_call_customer", args=[paid.pk])).status_code, 403)

	def test_ready_order_moves_to_kitchen_completed_card(self):
		order = self.order("preparing")
		old = self.order("completed")
		Order.objects.filter(pk=old.pk).update(completed_at=timezone.now() - timedelta(days=2))
		board, done = reverse("kitchen_panel"), reverse("kitchen_panel") + "?show=completed"
		self.client.force_login(self.kitchen)
		self.assertContains(self.client.get(board), order.order_number)
		self.assertNotContains(self.client.get(done), order.order_number)

		self.set_status(order, "ready")
		page = self.client.get(board)
		self.assertNotContains(page, order.order_number)
		self.assertContains(page, "All caught up!")
		page = self.client.get(done)
		self.assertContains(page, order.order_number)
		self.assertContains(page, "Waiting for pickup")
		self.assertNotContains(page, old.order_number)
		receipt = self.client.get(reverse("receipt", args=[self.table.number, order.pk]))
		self.assertContains(receipt, ">Completed</span>")
		self.assertContains(receipt, "Your order is ready!")

		self.client.force_login(self.cashier)
		self.assertContains(self.client.get(reverse("staff_panel")), order.order_number)
		self.set_status(order, "completed")
		self.client.force_login(self.kitchen)
		page = self.client.get(done)
		self.assertContains(page, "Collected")
		self.assertNotContains(page, "Back to preparing")

	def test_cashier_cannot_open_kitchen_but_can_pay_and_mark_ready(self):
		order = self.order("confirmed")
		self.client.force_login(self.cashier)
		self.assertRedirects(self.client.get(reverse("kitchen_panel")), reverse("staff_panel"))
		self.assertEqual(self.client.get(reverse("kitchen_new_orders")).status_code, 403)
		self.assertRedirects(self.client.get(reverse("menu_management")), reverse("staff_panel"))
		page = self.client.get(reverse("staff_panel"))
		for hidden in ("/staff/kitchen/", "/menu-management/", 'href="/admin/"'):
			self.assertNotContains(page, hidden)
		self.assertEqual(self.client.post(reverse("staff_mark_paid", args=[order.pk])).status_code, 200)
		self.assertEqual(self.set_status(order, "ready"), 200)
		self.assertEqual(self.set_status(order, "completed"), 200)

	def test_manager_opens_both_and_changes_roles(self):
		url = reverse("change_staff_role", args=[self.cashier.pk])
		self.client.force_login(self.cashier)
		self.assertEqual(self.client.post(url, {"role": "kitchen"}).status_code, 403)

		self.client.force_login(self.manager)
		for name in ("staff_panel", "kitchen_panel", "menu_management"):
			self.assertEqual(self.client.get(reverse(name)).status_code, 200)
		self.assertEqual(self.client.post(url, {"role": "owner"}).status_code, 400)
		self.assertEqual(
			self.client.post(reverse("change_staff_role", args=[self.manager.pk]), {"role": "kitchen"}).status_code, 404,
		)
		for role, page in (("kitchen", "kitchen_panel"), ("cashier", "staff_panel")):
			self.client.force_login(self.manager)
			self.assertTrue(self.client.post(url, {"role": role}).json()["success"])
			self.assertContains(self.client.get(reverse("manager_panel")), f'<option value="{role}" selected>')
			self.client.force_login(self.cashier)
			self.assertEqual(self.client.get(reverse(page)).status_code, 200)


class MarketingAccessTests(TestCase):
	def test_marketing_user_can_log_in_and_reach_promotions(self):
		_marketing_user()

		response = self.client.post(reverse("marketing_login"), {"username": "marketer", "password": "password"})

		self.assertRedirects(response, reverse("marketing_panel"))
		self.assertContains(self.client.get(reverse("marketing_panel")), "Promotions")

	def test_staff_cannot_use_marketing_panel(self):
		staff = get_user_model().objects.create_user(username="cook", password="password", is_staff=True)

		login = self.client.post(reverse("marketing_login"), {"username": "cook", "password": "password"})
		self.assertContains(login, "not a marketing team member")

		self.client.force_login(staff)
		response = self.client.get(reverse("marketing_panel"))
		self.assertRedirects(response, f"{reverse('marketing_login')}?next=%2Fmarketing%2F")

	def test_marketing_cannot_use_staff_panel_or_admin(self):
		self.client.force_login(_marketing_user())

		self.assertNotEqual(self.client.get(reverse("staff_panel")).status_code, 200)
		self.assertNotEqual(self.client.get("/admin/").status_code, 200)

	def test_manager_creates_marketing_user_without_staff_access(self):
		manager = get_user_model().objects.create_superuser(username="boss", password="password")
		self.client.force_login(manager)

		response = self.client.post(reverse("create_staff_user"), {
			"username": "promo-team", "password": "password", "role": "marketing",
		})

		self.assertTrue(response.json()["success"])
		user = get_user_model().objects.get(username="promo-team")
		self.assertFalse(user.is_staff)
		self.assertTrue(user.groups.filter(name="Marketing").exists())
		self.assertContains(self.client.get(reverse("manager_panel")), "promo-team")


class PromotionTests(TestCase):
	def setUp(self):
		self.client.force_login(_marketing_user())

	def test_marketing_creates_promotion_in_samoa_time(self):
		response = self.client.post(reverse("marketing_promotion_create"), {
			"title": "Lunch Stack",
			"badge": "New",
			"hero_image": _png(),
			"price": "15",
			"original_price": "20",
			"starts_at": "2026-10-14T09:00",
			"ends_at": "2026-10-21T21:00",
			"is_published": "on",
			"display_order": "0",
		})

		self.assertRedirects(response, reverse("marketing_panel"))
		promo = Promotion.objects.get(title="Lunch Stack")
		self.assertEqual(promo.savings, 5)
		# 9am in Apia (UTC+13) is 8pm the previous day in UTC.
		self.assertEqual((promo.starts_at.day, promo.starts_at.hour), (13, 20))
		self.assertIsNotNone(promo.created_by)

	def test_end_before_start_is_rejected(self):
		response = self.client.post(reverse("marketing_promotion_create"), {
			"title": "Backwards",
			"hero_image": _png(),
			"starts_at": "2026-10-21T09:00",
			"ends_at": "2026-10-14T09:00",
			"display_order": "0",
		})

		self.assertContains(response, "has to end after it starts")
		self.assertFalse(Promotion.objects.exists())

	def test_promotion_without_duration_is_live(self):
		response = self.client.post(reverse("marketing_promotion_create"), {
			"title": "Always On",
			"hero_image": _png(),
			"is_published": "on",
			"display_order": "0",
		})

		self.assertRedirects(response, reverse("marketing_panel"))
		promo = Promotion.objects.get(title="Always On")
		self.assertIsNone(promo.starts_at)
		self.assertIsNone(promo.ends_at)
		self.assertEqual(promo.status, "live")
		self.assertIn(promo, Promotion.objects.live())
		self.assertContains(self.client.get(reverse("marketing_panel")), "No end date")
		self.assertContains(self.client.get("/"), "Always On")

	def test_toggle_and_delete(self):
		promo = _promotion("Toggle me")

		self.client.post(reverse("marketing_promotion_toggle", args=[promo.pk]))
		promo.refresh_from_db()
		self.assertFalse(promo.is_published)

		self.client.post(reverse("marketing_promotion_delete", args=[promo.pk]))
		self.assertFalse(Promotion.objects.exists())


class LandingPromotionTests(TestCase):
	def test_only_live_published_promotions_show(self):
		_promotion("Live Deal", price="12.50")
		_promotion("Finished Deal", starts_in=timedelta(days=-5), ends_in=timedelta(minutes=-1))
		_promotion("Future Deal", starts_in=timedelta(days=1), ends_in=timedelta(days=3))
		_promotion("Draft Deal", is_published=False)

		response = self.client.get(reverse("index"))

		self.assertContains(response, "Live Deal")
		self.assertContains(response, "<sup>$</sup>12.50", html=False)
		self.assertNotContains(response, "Finished Deal")
		self.assertNotContains(response, "Future Deal")
		self.assertNotContains(response, "Draft Deal")
		self.assertNotContains(response, 'href="/marketing/')

	def test_section_is_absent_without_live_promotions(self):
		response = self.client.get(reverse("index"))

		self.assertNotContains(response, 'id="promotions"')



class MenuTransferAdminTests(TestCase):
	def setUp(self):
		admin_user = get_user_model().objects.create_superuser(username="admin", password="password")
		self.client.force_login(admin_user)
		self.burgers = Category.objects.create(name="Burgers", icon="🍔", order=1)
		self.item = MenuItem.objects.create(
			category=self.burgers,
			name="Cheese Burger",
			description="Classic",
			price="12.50",
			is_spicy=True,
			image=_png("cheese.png"),
		)

	def _upload(self, name, data):
		return self.client.post(
			reverse("admin:menu_menuitem_import"),
			{"file": SimpleUploadedFile(name, data)},
			follow=True,
		)

	def test_changelist_shows_buttons(self):
		response = self.client.get(reverse("admin:menu_menuitem_changelist"))

		self.assertContains(response, reverse("admin:menu_menuitem_export"))
		self.assertContains(response, reverse("admin:menu_menuitem_import"))

	def test_zip_round_trip_restores_items_and_photos(self):
		response = self.client.get(reverse("admin:menu_menuitem_export"))
		self.assertEqual(response["Content-Type"], "application/zip")
		export = response.content
		MenuItem.objects.all().delete()
		Category.objects.all().delete()

		response = self._upload("menu.zip", export)

		self.assertContains(response, "1 item(s) added")
		item = MenuItem.objects.get(name="Cheese Burger")
		self.assertEqual(item.category.icon, "🍔")
		self.assertEqual(str(item.price), "12.50")
		self.assertTrue(item.is_spicy)
		self.assertTrue(item.is_available)
		self.assertTrue(item.image.name.startswith("menu_items/"))
		with item.image.open("rb") as image_file:
			self.assertTrue(image_file.read().startswith(b"\x89PNG"))

	def test_csv_import_updates_existing_and_adds_new(self):
		csv_data = (
			"category,name,description,price,is_vegan\n"
			"burgers,cheese burger,Now with pickles,13.00,\n"
			"Drinks,Milkshake,Vanilla,6,yes\n"
		).encode()

		response = self._upload("menu.csv", csv_data)

		self.assertContains(response, "1 item(s) added, 1 updated, 1 new category")
		self.item.refresh_from_db()
		self.assertEqual(self.item.description, "Now with pickles")
		self.assertEqual(str(self.item.price), "13.00")
		self.assertTrue(self.item.image)
		self.assertTrue(MenuItem.objects.get(name="Milkshake").is_vegan)

	def test_invalid_rows_import_nothing(self):
		csv_data = (
			"category,name,price\n"
			"Drinks,Milkshake,6\n"
			"Drinks,Soda,cheap\n"
		).encode()

		response = self._upload("menu.csv", csv_data)

		self.assertContains(response, "Nothing was imported")
		self.assertContains(response, "Row 3")
		self.assertFalse(MenuItem.objects.filter(name="Milkshake").exists())

	def test_staff_without_permission_cannot_import(self):
		staff = get_user_model().objects.create_user(username="staff", password="password", is_staff=True)
		self.client.force_login(staff)

		response = self.client.get(reverse("admin:menu_menuitem_import"))

		self.assertEqual(response.status_code, 403)


class AnalyticsTests(TestCase):
	tag = "gtag/js?id=G-EMG71335WW"

	def test_public_pages_are_tracked(self):
		for name in ("index", "menu", "about", "location", "how_to_order"):
			with self.subTest(page=name):
				self.assertContains(self.client.get(reverse(name)), self.tag, count=1)

	def test_table_menu_is_tracked_only_after_token_is_removed(self):
		table = Table.objects.create(number=901)
		url = reverse("table_menu", args=[table.number])
		response = self.client.get(url, {"access": str(table.qr_access_token)})

		self.assertRedirects(response, url, fetch_redirect_response=False)
		self.assertContains(self.client.get(url), self.tag, count=1)

	def test_staff_pages_are_not_tracked(self):
		user = get_user_model().objects.create_superuser("boss", password="test-pass")
		order = Order.objects.create(table=Table.objects.create(number=902))
		for name in ("staff_login", "manager_login", "marketing_login"):
			with self.subTest(page=name):
				self.assertNotContains(self.client.get(reverse(name)), self.tag)

		self.client.force_login(user)
		for url in (
			reverse("staff_panel"),
			reverse("manager_panel"),
			reverse("marketing_panel"),
			reverse("dashboard"),
			reverse("staff_order_receipt", args=[order.id]),
		):
			with self.subTest(page=url):
				self.assertNotContains(self.client.get(url), self.tag)
