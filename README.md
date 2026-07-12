<h1 align="center">🛒 SmartCart</h1>

<p align="center">
A Full-Stack E-Commerce Web Application built using <b>Python</b>, <b>Flask</b>, <b>React</b>, <b>MySQL</b>, and <b>Razorpay</b>.
</p>

<p align="center">

<img src="https://img.shields.io/badge/Python-3.13-blue?logo=python">
<img src="https://img.shields.io/badge/Flask-Backend-black?logo=flask">
<img src="https://img.shields.io/badge/React-Frontend-61DAFB?logo=react">
<img src="https://img.shields.io/badge/MySQL-Database-blue?logo=mysql">
<img src="https://img.shields.io/badge/Razorpay-Payment-02042B">
<img src="https://img.shields.io/badge/Status-Completed-success">

</p>

---

# 📖 Overview

SmartCart is a full-stack e-commerce web application developed using **Flask**, **React**, and **MySQL**. The platform enables users to browse products, manage shopping carts, complete secure online payments using Razorpay, and track orders. It also includes a comprehensive **Admin Dashboard** for managing products, users, inventory, and customer orders.

The project demonstrates practical implementation of **REST APIs, Authentication, Payment Gateway Integration, Relational Database Design, CRUD Operations, Session Management, and PDF Invoice Generation**.

---

# ✨ Features

## 👤 Customer Module

- 🔐 User Registration & Login
- 🛍 Product Browsing
- 🔎 Live Product Search
- ❤️ Wishlist Management
- 🛒 Shopping Cart
- 🎟 Coupon Code Support
- 📍 Address Management
- 💳 Razorpay Payment Integration
- 📦 Order Tracking
- ❌ Order Cancellation
- 📄 PDF Invoice Download
- 📧 Email Notifications

---

## 👨‍💼 Admin Module

- 📊 Dashboard Analytics
- 📦 Product CRUD Operations
- 👥 User Management
- 📋 Order Management
- 📈 Revenue Statistics
- 📂 Inventory Management
- 🖼 Product Image Upload
- 👤 Admin Profile Management

---

# 🛠 Tech Stack

| Category | Technologies |
|-----------|--------------|
| **Frontend** | HTML5, CSS3, JavaScript, React, Bootstrap |
| **Backend** | Python, Flask |
| **Database** | MySQL, SQLite |
| **Payment Gateway** | Razorpay |
| **Authentication** | Flask Sessions, Bcrypt |
| **REST APIs** | Flask REST APIs |
| **Utilities** | Flask-Mail, xhtml2pdf |

---

# 🏗 System Architecture

```text
                    User
                     │
                     ▼
      React / HTML / CSS / JavaScript
                     │
              REST API Requests
                     │
                     ▼
              Flask Backend Server
       ┌─────────────┼─────────────┐
       ▼             ▼             ▼
Authentication   Product APIs   Order APIs
       │             │             │
       └─────────────┼─────────────┘
                     ▼
              MySQL Database
          ┌──────────┴──────────┐
          ▼                     ▼
    Razorpay Payment      PDF Generator
          │                     │
          ▼                     ▼
   Payment Success      Invoice Generation
```

---

# 📂 Project Structure

```text
SmartCart/
│
├── static/
│   ├── css/
│   ├── js/
│   ├── images/
│   └── uploads/
│
├── templates/
│   ├── admin/
│   ├── user/
│   └── base.html
│
├── utils/
│   └── pdf_generator.py
│
├── app.py
├── config.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

# 📸 Application Screenshots

> Screenshots will be added soon.

## 🏠 Home Page

<p align="center">
<img src="images/home.png" width="900">
</p>

---

## 🛍 Product Listing

<p align="center">
<img src="images/products.png" width="900">
</p>

---

## 🛒 Shopping Cart

<p align="center">
<img src="images/cart.png" width="900">
</p>

---

## 💳 Razorpay Checkout

<p align="center">
<img src="images/payment.png" width="900">
</p>

---

## 📊 Admin Dashboard

<p align="center">
<img src="images/dashboard.png" width="900">
</p>

---

# ⚙ Installation

### Clone Repository

```bash
git clone https://github.com/Achyuth45/Flask-Ecommerce-App.git
```

### Navigate to Project

```bash
cd Flask-Ecommerce-App
```

### Create Virtual Environment

```bash
python -m venv venv
```

### Activate Environment

**Windows**

```bash
venv\Scripts\activate
```

**Linux / macOS**

```bash
source venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment Variables

Create a `.env` file in the project root.

```env
SECRET_KEY=your_secret_key

DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=smartcart_db

MAIL_USERNAME=your_email@gmail.com
MAIL_PASSWORD=your_gmail_app_password

RAZORPAY_KEY_ID=your_key

RAZORPAY_KEY_SECRET=your_secret
```

### Run the Application

```bash
python app.py
```

Visit:

```
http://127.0.0.1:5000
```

---

# 🔐 Security Features

- Password Hashing using Bcrypt
- Session-Based Authentication
- Environment Variables for Sensitive Credentials
- Secure Razorpay Payment Integration
- Role-Based Access Control

---

# 🚀 Future Enhancements

- 🤖 AI Product Recommendation System
- 🔑 JWT Authentication
- ☁ Cloud Deployment
- 🐳 Docker Support
- 📱 Progressive Web App (PWA)
- 📧 Email Verification
- 📊 Sales Prediction using Machine Learning

---

# 📚 Learning Outcomes

This project strengthened my understanding of:

- Full-Stack Web Development
- Flask Framework
- REST API Development
- Authentication & Authorization
- Payment Gateway Integration
- MySQL Database Design
- CRUD Operations
- Session Management
- PDF Invoice Generation
- Git & GitHub Workflow

---

# 👨‍💻 Author

**Achyuth**

GitHub: https://github.com/Achyuth45

LinkedIn: *http://www.linkedin.com/in/achyuth-chandanapu-653a81371*

---

<p align="center">

⭐ If you found this project useful, consider giving it a Star!

</p>
