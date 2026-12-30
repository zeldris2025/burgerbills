# 👨‍💼 Burger Bills - Staff Operations Guide

## Staff Panel Access

### **How to Login**
1. Go to: `http://your-site.com/staff/login/`
2. Enter your **staff username** and **password**
3. Click **"Login"**
4. Your own screen opens: **Cashier** or **Kitchen**, depending on your access level

---

## 📊 Staff Panel Overview

The staff panel has several sections:

| Section | Purpose |
|---------|---------|
| **All Orders** | View ALL orders from all tables |
| **Kitchen View** | Prep area - see orders to cook |
| **Ready Orders** | Orders finished, waiting for customer |
| **Staff Settings** | Account management |

---

## 🔑 Access Levels

| Level | Can use |
|---|---|
| **Cashier** | Cashier screen, dashboard, orders, payments and reports |
| **Kitchen** | Kitchen screen only: paid orders and the Ready button |
| **Marketing** | Website promotions only |
| **Manager** | Everything |

Managers set each person's level in the **Manager Panel**.

---

## 💵 Cashier Workflow - Taking Payment

1. A new order rings on the **Cashier** screen under **"Awaiting payment"**
2. The customer comes to the counter to pay
3. Take the payment, then click **"Paid"**
   - The order goes to the kitchen
   - The customer's phone shows that payment was received
4. If the customer changes their mind, click **"Cancel order"**

---

## 🍳 Kitchen Workflow - Making Food

### **Step 1: View New Orders** 
- Sign in at `/staff/login/` with a **Kitchen** account - it opens the kitchen screen
- See list of **paid orders** (newest first) - unpaid orders never show here
- Each order shows:
  - 📋 Order number
  - 🪑 Table number
  - 📝 Items to cook
  - ⏱️ Time ordered

### **Step 2: Start Cooking**
- Read the **special requests** for each item
- Cook according to specifications:
  - "No onions" = Don't add onions
  - "Extra cheese" = Add extra
  - "Well done" = Cook longer
- Work efficiently!

### **Step 3: Mark as Ready**
- When order is complete, click **"Ready"** (the kitchen or the cashier can do this)
- **Order status changes to: READY**
- Customer's phone alerts them that their order is ready
- The order leaves the main kitchen screen. Tap the **"Completed"** card to check it again, or to send it back to preparing

### **Step 4: Order Complete**
- After customer receives food, staff marks as **"Complete"**
- Order moves out of active list
- Can be viewed in **"Reports"** section for records

---

## 📞 Calling Customers

### **When Order is Ready**

1. Look in **"Ready Orders"** section
2. Find the customer's **table number**
3. **Call out their table number** loudly:
   - "Table 5, your order is ready!"
   - "Order for Table 5!"

4. Click **"Call Customer"** button (optional)
   - This records that you notified them
   - Useful for tracking response time

5. **Serve the food** to the table
6. Mark as **"Complete"**

---

## 📋 Order Status Flow

```
PENDING (Customer is still filling their cart)
   ↓
AWAITING PAYMENT (Order submitted, customer pays at the counter)
   ↓  cashier clicks Paid
PREPARING (Sent to the kitchen)
   ↓  cashier or kitchen clicks Ready
   ↓
READY (Food is done, ready to serve)
   ↓
COMPLETED (Customer has received food)
```

---

## 🔍 Finding Specific Orders

### **Method 1: Browse All Orders**
- Go to **"All Orders"**
- See all orders on the screen
- Orders show table numbers clearly

### **Method 2: Search by Table**
- If a customer asks about their order
- Look for their **table number** in the list
- Check the **status**

### **Method 3: Check Kitchen View**
- See just the **paid orders** that need cooking
- Fastest way to see what needs to be made

---

## ⏱️ Tracking Order Times

Each order shows:
- **Time ordered** - when customer placed the order
- **Estimated time** - expected ready time (usually 20 min)
- **Actual time** - how long it took

**If an order is taking too long:**
1. Check if there are special requests
2. Prioritize based on customer wait time
3. Communicate with kitchen team

---

## 📊 Dashboard & Reports

### **View Metrics:**
- Total orders today
- Average order time
- Most popular items
- Peak hours
- Revenue (if configured)

### **Use for:**
- Planning staffing needs
- Identifying busy times
- Training & improvement
- Inventory planning

---

## 🔐 Logging Out

**Always logout when leaving:**
- Click **"Logout"** button (top right)
- Closes your session
- Prevents unauthorized access

---

## 🆘 Troubleshooting

### **Problem: Order doesn't update**
- **Solution:** Refresh the page (F5)
- System syncs automatically but refresh helps

### **Problem: Can't see a table's orders**
- **Solution:** 
  - Check if table number is correct
  - Try "All Orders" view
  - Ask the customer for their table number

### **Problem: Customer says they didn't receive order**
- **Solution:**
  - Check order status in system
  - Look at when it was marked ready
  - Review who called/served it

### **Problem: Forgot password**
- **Solution:** 
  - Contact manager for password reset
  - Don't write passwords down!

---

## 💡 Best Practices

✅ **DO:**
- Check orders regularly (every 2-3 minutes)
- Call customers promptly when ready
- Read special requests carefully
- Keep kitchen view visible during rush
- Mark orders as complete after serving

❌ **DON'T:**
- Leave pending orders unread
- Forget to call customers
- Ignore special requests
- Close browser without logout
- Share login credentials

---

## 📞 Quick Reference

| Action | Steps |
|--------|-------|
| **Check new orders** | Kitchen → To prepare |
| **Mark ready** | Select order → "Mark as Ready" |
| **Call customer** | Find table → Call out number |
| **Complete order** | "Mark as Complete" |
| **View reports** | Dashboard → Reports tab |
| **Logout safely** | Top right → Logout |

---

## 🚀 Daily Operations Checklist

**Start of Shift:**
- ✅ Login to staff panel
- ✅ Check if any pending orders from last shift
- ✅ Confirm kitchen is ready

**During Service:**
- ✅ Check orders every 2-3 minutes
- ✅ Read all special requests
- ✅ Call customers when food is ready
- ✅ Mark orders as complete
- ✅ Keep kitchen view updated

**End of Shift:**
- ✅ Check no pending orders remain
- ✅ Logout properly
- ✅ Report any issues to manager

---

## 📧 Need Help?

- 📞 **Ask your manager**
- 💬 **Check this guide** for common issues
- 🔄 **Refresh the page** if something seems stuck
- ⚠️ **Report bugs** to IT staff

---

**Thank you for excellent customer service! 🌟**
