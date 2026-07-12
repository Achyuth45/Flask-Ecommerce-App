from flask import Flask, render_template, request, redirect, session, flash, jsonify
from flask_mail import Mail, Message
from flask import make_response
from utils.pdf_generator import generate_pdf
import mysql.connector
import bcrypt
import random
import config
import razorpay

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

# Razorpay Client
razorpay_client = razorpay.Client(
    auth=(
        config.RAZORPAY_KEY_ID,
        config.RAZORPAY_KEY_SECRET
    )
)

# Email config
app.config['MAIL_SERVER'] = config.MAIL_SERVER
app.config['MAIL_PORT'] = config.MAIL_PORT
app.config['MAIL_USE_TLS'] = config.MAIL_USE_TLS
app.config['MAIL_USERNAME'] = config.MAIL_USERNAME
app.config['MAIL_PASSWORD'] = config.MAIL_PASSWORD

mail = Mail(app)

# DB Connection
def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME
    )

# -------------------- HOME --------------------
@app.route('/')
def home():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM products ORDER BY product_id DESC LIMIT 8"
    )

    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/home.html",
        products=products
    )

# -------------------- ADMIN SIGNUP --------------------
@app.route('/admin-signup', methods=['GET', 'POST'])
def admin_signup():
    if request.method == "GET":
        return render_template("admin/admin_signup.html")

    name = request.form['name']
    email = request.form['email']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT admin_id FROM admin WHERE email=%s", (email,))
    existing_admin = cursor.fetchone()
    cursor.close()
    conn.close()

    if existing_admin:
        flash("This email is already registered. Please login instead.", "danger")
        return redirect('/admin-signup')

    session['signup_name'] = name
    session['signup_email'] = email

    otp = random.randint(100000, 999999)
    session['otp'] = otp

    message = Message(
        subject="SmartCart Admin OTP",
        sender=config.MAIL_USERNAME,
        recipients=[email]
    )
    message.body = f"Your OTP for SmartCart Admin Registration is: {otp}"
    mail.send(message)

    flash("OTP sent to your email!", "success")
    return redirect('/verify-otp')

# -------------------- VERIFY OTP --------------------
@app.route('/verify-otp', methods=['GET'])
def verify_otp_get():
    return render_template("admin/verify_otp.html")

@app.route('/verify-otp', methods=['POST'])
def verify_otp_post():
    user_otp = request.form['otp']
    password = request.form['password']

    if str(session.get('otp')) != str(user_otp):
        flash("Invalid OTP. Try again!", "danger")
        return redirect('/verify-otp')

    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO admin (name, email, password) VALUES (%s, %s, %s)",
        (session['signup_name'], session['signup_email'], hashed_password)
    )
    conn.commit()
    cursor.close()
    conn.close()

    session.pop('otp', None)
    session.pop('signup_name', None)
    session.pop('signup_email', None)

    flash("Admin Registered Successfully!", "success")
    return redirect('/admin-login')

# -------------------- ADMIN LOGIN --------------------
@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'GET':
        return render_template("admin/admin_login.html")

    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM admin WHERE email=%s", (email,))
    admin = cursor.fetchone()
    cursor.close()
    conn.close()

    if admin is None:
        flash("Email not found! Please register first.", "danger")
        return redirect('/admin-login')

    stored_hashed_password = admin['password'].encode('utf-8')

    if not bcrypt.checkpw(password.encode('utf-8'), stored_hashed_password):
        flash("Incorrect password! Try again.", "danger")
        return redirect('/admin-login')

    session['admin_id'] = admin['admin_id']
    session['admin_name'] = admin['name']
    session['admin_email'] = admin['email']

    flash("Login Successful!", "success")
    return redirect('/admin-dashboard')

# -------------------- ADMIN DASHBOARD --------------------
@app.route('/admin-dashboard')
def admin_dashboard():
    if 'admin_id' not in session:
        flash("Please login to access dashboard!", "danger")
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1. Total counts
    cursor.execute("SELECT COUNT(*) as cnt FROM users")
    total_users = cursor.fetchone()['cnt'] or 0

    cursor.execute("SELECT COUNT(*) as cnt FROM products")
    total_products = cursor.fetchone()['cnt'] or 0

    cursor.execute("SELECT COUNT(*) as cnt FROM orders")
    total_orders = cursor.fetchone()['cnt'] or 0

    cursor.execute("SELECT SUM(amount) as rev FROM orders WHERE payment_status = 'PAID'")
    total_revenue = cursor.fetchone()['rev'] or 0.0

    # 2. Recent orders
    cursor.execute("""
        SELECT o.*, u.name as user_name 
        FROM orders o 
        JOIN users u ON o.user_id = u.user_id 
        ORDER BY o.created_at DESC LIMIT 5
    """)
    recent_orders = cursor.fetchall()

    # 3. Recent users
    cursor.execute("SELECT * FROM users ORDER BY user_id DESC LIMIT 5")
    recent_users = cursor.fetchall()

    # 4. Top selling products
    cursor.execute("""
        SELECT product_name, SUM(quantity) as total_qty, SUM(quantity * price) as total_sales 
        FROM order_items 
        GROUP BY product_id, product_name 
        ORDER BY total_qty DESC LIMIT 5
    """)
    top_products = cursor.fetchall()

    # 5. Chart data (Revenue by date)
    cursor.execute("""
        SELECT DATE_FORMAT(created_at, '%Y-%m-%d') as date, SUM(amount) as revenue 
        FROM orders 
        WHERE payment_status = 'PAID' 
        GROUP BY date 
        ORDER BY date ASC LIMIT 10
    """)
    chart_data = cursor.fetchall()
    
    chart_labels = [row['date'] for row in chart_data]
    chart_values = [float(row['revenue']) for row in chart_data]

    cursor.close()
    conn.close()

    return render_template(
        "admin/dashboard.html",
        admin_name=session['admin_name'],
        total_users=total_users,
        total_products=total_products,
        total_orders=total_orders,
        total_revenue=total_revenue,
        recent_orders=recent_orders,
        recent_users=recent_users,
        top_products=top_products,
        chart_labels=chart_labels,
        chart_values=chart_values
    )

# -------------------- ADMIN LOGOUT --------------------
@app.route('/admin-logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    session.pop('admin_email', None)

    flash("Logged out successfully.", "success")
    return redirect('/admin-login')

import os
from werkzeug.utils import secure_filename

# ------------------- IMAGE UPLOAD PATH -------------------
UPLOAD_FOLDER = 'static/uploads/product_images'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ------------------- ADMIN PROFILE IMAGE PATH -------------------
ADMIN_UPLOAD_FOLDER = 'static/uploads/admin_profiles'
app.config['ADMIN_UPLOAD_FOLDER'] = ADMIN_UPLOAD_FOLDER


# =================================================================
# ROUTE 7: SHOW ADD PRODUCT PAGE (Protected Route)
# =================================================================
@app.route('/admin/add-item', methods=['GET'])
def add_item_page():

    # Only logged-in admin can access
    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    return render_template("admin/add_item.html")



# =================================================================
# ROUTE 8: ADD PRODUCT INTO DATABASE
# =================================================================
@app.route('/admin/add-item', methods=['POST'])
def add_item():

    # Check admin session
    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    # 1️⃣ Get form data
    name = request.form['name']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']
    stock = request.form.get('stock', 0)
    image_file = request.files['image']

    # 2️⃣ Validate image upload
    if image_file.filename == "":
        flash("Please upload a product image!", "danger")
        return redirect('/admin/add-item')

    # 3️⃣ Secure the file name
    filename = secure_filename(image_file.filename)

    # 4️⃣ Create full path
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    # 5️⃣ Save image into folder
    image_file.save(image_path)

    # 6️⃣ Insert product into database
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO products (name, description, category, price, image, stock) VALUES (%s, %s, %s, %s, %s, %s)",
        (name, description, category, price, filename, stock)
    )

    conn.commit()
    cursor.close()
    conn.close()

    flash("Product added successfully!", "success")
    return redirect('/admin/add-item')






#=================================================================
# ROUTE 10: VIEW SINGLE PRODUCT DETAILS
# =================================================================
@app.route('/admin/view-item/<int:item_id>')
def view_item(item_id):

    # Check admin session
    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM products WHERE product_id = %s", (item_id,))
    product = cursor.fetchone()

    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    return render_template("admin/view_item.html", product=product)

# =================================================================
# ROUTE 11: SHOW UPDATE FORM WITH EXISTING DATA
# =================================================================
@app.route('/admin/update-item/<int:item_id>', methods=['GET'])
def update_item_page(item_id):

    # Check login
    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    # Fetch product data
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM products WHERE product_id = %s", (item_id,))
    product = cursor.fetchone()

    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    return render_template("admin/update_item.html", product=product)

# =================================================================
# ROUTE 13:UPDATED PRODUCT LIST WITH SEARCH + CATEGORY FILTER
# =================================================================
@app.route('/admin/item-list')
def item_list():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    search = request.args.get('search', '')
    category_filter = request.args.get('category', '')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1️⃣ Fetch category list for dropdown
    cursor.execute("SELECT DISTINCT category FROM products")
    categories = cursor.fetchall()

    # 2️⃣ Build dynamic query based on filters
    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE %s"
        params.append("%" + search + "%")

    if category_filter:
        query += " AND category = %s"
        params.append(category_filter)

    cursor.execute(query, params)
    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin/item_list.html",
        products=products,
        categories=categories
    )
# =================================================================
#  route-13 DELETE PRODUCT (DELETE DB ROW + DELETE IMAGE FILE)
# =================================================================
@app.route('/admin/delete-item/<int:item_id>')
def delete_item(item_id):

    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1️⃣ Fetch product to get image name
    cursor.execute("SELECT image FROM products WHERE product_id=%s", (item_id,))
    product = cursor.fetchone()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    image_name = product['image']

    # Delete image from folder
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_name)
    if os.path.exists(image_path):
        os.remove(image_path)

    # 2️⃣ Delete product from DB
    cursor.execute("DELETE FROM products WHERE product_id=%s", (item_id,))
    conn.commit()

    cursor.close()
    conn.close()

    flash("Product deleted successfully!", "success")
    return redirect('/admin/item-list')

# =================================================================
# ROUTE-12: UPDATE PRODUCT + OPTIONAL IMAGE REPLACE
# =================================================================
@app.route('/admin/update-item/<int:item_id>', methods=['POST'])
def update_item(item_id):

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    name = request.form['name']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']

    new_image = request.files['image']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM products WHERE product_id=%s",
        (item_id,)
    )

    product = cursor.fetchone()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    old_image_name = product['image']

    if new_image and new_image.filename != "":

        filename = secure_filename(new_image.filename)

        image_path = os.path.join(
            app.config['UPLOAD_FOLDER'],
            filename
        )

        new_image.save(image_path)

        old_image_path = os.path.join(
            app.config['UPLOAD_FOLDER'],
            old_image_name
        )

        if os.path.exists(old_image_path):
            os.remove(old_image_path)

        final_image_name = filename

    else:
        final_image_name = old_image_name

    stock = request.form.get('stock', 0)
    cursor.execute("""
        UPDATE products
        SET name=%s,
            description=%s,
            category=%s,
            price=%s,
            image=%s,
            stock=%s
        WHERE product_id=%s
    """,
    (
        name,
        description,
        category,
        price,
        final_image_name,
        stock,
        item_id
    ))

    conn.commit()

    cursor.close()
    conn.close()

    flash("Product updated successfully!", "success")
    return redirect('/admin/item-list')

# =================================================================
# ADMIN PROFILE PAGE
# =================================================================
@app.route('/admin/profile', methods=['GET'])
def admin_profile():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    admin_id = session['admin_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM admin WHERE admin_id=%s",
        (admin_id,)
    )

    admin = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template(
        "admin/admin_profile.html",
        admin=admin
    )

# =================================================================
# UPDATE ADMIN PROFILE
# =================================================================
@app.route('/admin/profile', methods=['POST'])
def update_admin_profile():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    admin_id = session['admin_id']

    name = request.form['name']
    email = request.form['email']
    password = request.form['password']

    new_image = request.files.get('profile_image')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT admin_id,
               name,
               email,
               password,
               profile_image
        FROM admin
        WHERE admin_id=%s
        """,
        (admin_id,)
    )

    admin = cursor.fetchone()

    if not admin:
        flash("Admin not found!", "danger")
        return redirect('/admin-login')

    print("ADMIN DATA =", admin)

    old_image_name = admin.get('profile_image')

    # Password Update
    if password.strip():

        hashed_password = bcrypt.hashpw(
            password.encode('utf-8'),
            bcrypt.gensalt()
        )

    else:
        hashed_password = admin['password']

    # Image Update
    if new_image and new_image.filename != "":

        filename = secure_filename(new_image.filename)

        image_path = os.path.join(
            app.config['ADMIN_UPLOAD_FOLDER'],
            filename
        )

        new_image.save(image_path)

        # Delete old image if exists
        if old_image_name:

            old_image_path = os.path.join(
                app.config['ADMIN_UPLOAD_FOLDER'],
                old_image_name
            )

            if os.path.exists(old_image_path):
                os.remove(old_image_path)

        final_image_name = filename

    else:
        final_image_name = old_image_name

    cursor.execute("""
        UPDATE admin
        SET
            name=%s,
            email=%s,
            password=%s,
            profile_image=%s
        WHERE admin_id=%s
    """,
    (
        name,
        email,
        hashed_password,
        final_image_name,
        admin_id
    ))

    conn.commit()

    cursor.close()
    conn.close()

    session['admin_name'] = name
    session['admin_email'] = email

    flash(
        "Profile Updated Successfully!",
        "success"
    )

    return redirect('/admin/profile')


# =================================================================
# USER REGISTRATION
# =================================================================
@app.route('/user-register', methods=['GET', 'POST'])
def user_register():

    if request.method == 'GET':
        return render_template("user/user_register.html")

    name = request.form['name']
    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM users WHERE email=%s",
        (email,)
    )

    existing_user = cursor.fetchone()

    if existing_user:

        flash(
            "Email already registered!",
            "danger"
        )

        cursor.close()
        conn.close()

        return redirect('/user-register')

    hashed_password = bcrypt.hashpw(
        password.encode('utf-8'),
        bcrypt.gensalt()
    )

    cursor.execute(
        """
        INSERT INTO users
        (name,email,password)
        VALUES(%s,%s,%s)
        """,
        (
            name,
            email,
            hashed_password
        )
    )

    conn.commit()

    cursor.close()
    conn.close()

    flash(
        "Registration Successful!",
        "success"
    )

    return redirect('/user-login')

# =================================================================
# USER LOGIN
# =================================================================
@app.route('/user-login', methods=['GET', 'POST'])
def user_login():

    if request.method == 'GET':
        return render_template("user/user_login.html")

    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM users WHERE email=%s",
        (email,)
    )

    user = cursor.fetchone()

    cursor.close()
    conn.close()

    if not user:

        flash(
            "Email not found!",
            "danger"
        )

        return redirect('/user-login')

    if not bcrypt.checkpw(
        password.encode('utf-8'),
        user['password'].encode('utf-8')
    ):

        flash(
            "Incorrect Password!",
            "danger"
        )

        return redirect('/user-login')

    session['user_id'] = user['user_id']
    session['user_name'] = user['name']
    session['user_email'] = user['email']

    flash(
        "Login Successful!",
        "success"
    )

    return redirect('/user-dashboard')

# =================================================================
# USER DASHBOARD
# =================================================================
@app.route('/user-dashboard')
def user_dashboard():

    if 'user_id' not in session:

        flash(
            "Please login first!",
            "danger"
        )

        return redirect('/user-login')

    return render_template(
        "user/user_home.html",
        user_name=session['user_name']
    )

# =================================================================
# USER LOGOUT
# =================================================================
@app.route('/user-logout')
def user_logout():

    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('user_email', None)

    flash(
        "Logged Out Successfully!",
        "success"
    )

    return redirect('/user-login')

# =================================================================
# USER PRODUCTS
# =================================================================
@app.route('/user/products')
def user_products():

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    search = request.args.get('search', '')
    category_filter = request.args.get('category', '')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT DISTINCT category FROM products"
    )

    categories = cursor.fetchall()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE %s"
        params.append("%" + search + "%")

    if category_filter:
        query += " AND category=%s"
        params.append(category_filter)

    cursor.execute(query, params)

    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/user_products.html",
        products=products,
        categories=categories
    )

# =================================================================
# PRODUCT DETAILS
# =================================================================
@app.route('/user/product/<int:product_id>')
def user_product_details(product_id):

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM products WHERE product_id=%s",
        (product_id,)
    )

    product = cursor.fetchone()

    if not product:
        cursor.close()
        conn.close()
        flash("Product not found!", "danger")
        return redirect('/user/products')

    # Fetch reviews
    cursor.execute("""
        SELECT r.*, u.name as user_name, u.profile_image as user_profile
        FROM reviews r
        JOIN users u ON r.user_id = u.user_id
        WHERE r.product_id = %s
        ORDER BY r.created_at DESC
    """, (product_id,))
    reviews = cursor.fetchall()

    # Calculate average and count
    cursor.execute("""
        SELECT AVG(rating) as avg_rating, COUNT(review_id) as review_count
        FROM reviews
        WHERE product_id = %s
    """, (product_id,))
    rating_data = cursor.fetchone()
    
    avg_rating = round(rating_data['avg_rating'], 1) if rating_data['avg_rating'] else 0.0
    review_count = rating_data['review_count'] or 0

    # Check if item is wishlisted
    cursor.execute(
        "SELECT wishlist_id FROM wishlist WHERE user_id=%s AND product_id=%s",
        (session['user_id'], product_id)
    )
    wishlisted = cursor.fetchone() is not None

    cursor.close()
    conn.close()

    return render_template(
        "user/product_details.html",
        product=product,
        reviews=reviews,
        avg_rating=avg_rating,
        review_count=review_count,
        wishlisted=wishlisted
    )

# =================================================================
# ADD TO CART
# =================================================================
@app.route('/user/add-to-cart/<int:product_id>')
def add_to_cart(product_id):

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM products WHERE product_id=%s",
        (product_id,)
    )

    product = cursor.fetchone()

    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/user/products')

    if product['stock'] <= 0:
        flash("Sorry, this product is currently out of stock!", "danger")
        return redirect('/user/products')

    if 'cart' not in session:
        session['cart'] = {}

    cart = session['cart']

    pid = str(product_id)

    if pid in cart:
        if cart[pid]['quantity'] + 1 > product['stock']:
            flash(f"Cannot add more. Only {product['stock']} units available in stock.", "warning")
            return redirect('/user/cart')
        cart[pid]['quantity'] += 1

    else:

        cart[pid] = {
            'name': product['name'],
            'price': float(product['price']),
            'image': product['image'],
            'quantity': 1
        }

    session['cart'] = cart
    session.modified = True

    flash("Added To Cart!", "success")

    return redirect('/user/products')

# =================================================================
# VIEW CART
# =================================================================
@app.route('/user/cart')
def view_cart():

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    cart = session.get('cart', {})

    grand_total = 0

    for item in cart.values():

        grand_total += (
            item['price'] *
            item['quantity']
        )

    return render_template(
        "user/cart.html",
        cart=cart,
        grand_total=grand_total
    )

# =================================================================
# INCREASE QUANTITY
# =================================================================
@app.route('/user/cart/increase/<pid>')
def increase_quantity(pid):

    cart = session.get('cart', {})

    if pid in cart:

        cart[pid]['quantity'] += 1

    session['cart'] = cart
    session.modified = True

    return redirect('/user/cart')
# =================================================================
# DECREASE QUANTITY
# =================================================================
@app.route('/user/cart/decrease/<pid>')
def decrease_quantity(pid):

    cart = session.get('cart', {})

    if pid in cart:

        cart[pid]['quantity'] -= 1

        if cart[pid]['quantity'] <= 0:
            del cart[pid]

    session['cart'] = cart
    session.modified = True

    return redirect('/user/cart')


# =================================================================
# REMOVE PRODUCT
# =================================================================
@app.route('/user/cart/remove/<pid>')
def remove_from_cart(pid):

    cart = session.get('cart', {})

    if pid in cart:
        del cart[pid]

    session['cart'] = cart
    session.modified = True

    flash(
        "Item Removed!",
        "success"
    )

    return redirect('/user/cart')

# =================================================================
# RAZORPAY PAYMENT PAGE
# =================================================================
@app.route('/user/pay')
def user_pay():

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    cart = session.get('cart', {})

    if not cart:
        flash("Your cart is empty!", "danger")
        return redirect('/user/cart')

    # Check address is selected
    if not session.get('selected_address_id'):
        flash("Please select a delivery address first.", "warning")
        return redirect('/user/select-address')

    # Get selected items
    selected_ids = session.get('selected_cart_ids', [])
    if not selected_ids:
        selected_ids = list(cart.keys())
        session['selected_cart_ids'] = selected_ids
        session.modified = True

    subtotal = 0.0
    for pid in selected_ids:
        if pid in cart:
            subtotal += cart[pid]['price'] * cart[pid]['quantity']
        else:
            flash("Some selected items are no longer in your cart.", "danger")
            return redirect('/user/cart')

    coupon_code = session.get('coupon_code')
    discount_amount = 0.0
    if coupon_code:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM coupons WHERE code = %s AND active = 1", (coupon_code,))
        coupon = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if coupon:
            if subtotal >= float(coupon['min_cart_amount']):
                if coupon['discount_type'] == 'percentage':
                    discount_amount = subtotal * (float(coupon['discount_value']) / 100.0)
                else:
                    discount_amount = float(coupon['discount_value'])
            else:
                session.pop('coupon_code', None)
                flash(f"Coupon {coupon_code} requires a minimum subtotal of ₹{coupon['min_cart_amount']}", "warning")
        else:
            session.pop('coupon_code', None)

    final_total = max(0.0, subtotal - discount_amount)

    razorpay_amount = int(final_total * 100)

    razorpay_order = razorpay_client.order.create({
        "amount": razorpay_amount,
        "currency": "INR",
        "payment_capture": "1"
    })

    session['razorpay_order_id'] = razorpay_order['id']

    return render_template(
        "user/payment.html",
        amount=final_total,
        subtotal=subtotal,
        discount=discount_amount,
        coupon_code=coupon_code,
        key_id=config.RAZORPAY_KEY_ID,
        order_id=razorpay_order['id']
    )

# =================================================================
# PAYMENT SUCCESS
# =================================================================
@app.route('/payment-success')
def payment_success():

    payment_id = request.args.get('payment_id')
    order_id = request.args.get('order_id')

    return render_template(
        "user/payment_success.html",
        payment_id=payment_id,
        order_id=order_id
    )

@app.route('/verify-payment', methods=['POST'])
def verify_payment():

    if 'user_id' not in session:
        return redirect('/user-login')

    payment_id = request.form.get('razorpay_payment_id')
    razorpay_order_id = request.form.get('razorpay_order_id')
    razorpay_signature = request.form.get('razorpay_signature')

    payload = {
        'razorpay_order_id': razorpay_order_id,
        'razorpay_payment_id': payment_id,
        'razorpay_signature': razorpay_signature
    }

    try:

        razorpay_client.utility.verify_payment_signature(
            payload
        )

        cart = session.get('cart', {})
        selected_ids = session.get('selected_cart_ids', [])
        if not selected_ids:
            selected_ids = list(cart.keys())

        # Retrieve address
        address_id = session.get('selected_address_id')
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM addresses WHERE address_id=%s AND user_id=%s", (address_id, session['user_id']))
        address = cursor.fetchone()
        
        if not address:
            cursor.close()
            conn.close()
            return "Delivery address missing. Please contact support."

        subtotal = 0.0
        for pid in selected_ids:
            if pid in cart:
                subtotal += cart[pid]['price'] * cart[pid]['quantity']
                
        coupon_code = session.get('coupon_code')
        discount_amount = 0.0
        if coupon_code:
            cursor.execute("SELECT * FROM coupons WHERE code = %s AND active = 1", (coupon_code,))
            coupon = cursor.fetchone()
            if coupon and subtotal >= float(coupon['min_cart_amount']):
                if coupon['discount_type'] == 'percentage':
                    discount_amount = subtotal * (float(coupon['discount_value']) / 100.0)
                else:
                    discount_amount = float(coupon['discount_value'])
                    
        total_amount = max(0.0, subtotal - discount_amount)

        # Save order
        cursor.execute("""
            INSERT INTO orders
            (
                user_id,
                razorpay_order_id,
                razorpay_payment_id,
                amount,
                payment_status,
                full_name,
                mobile,
                house_no,
                area,
                city,
                state,
                pincode,
                coupon_code,
                discount_amount,
                order_status
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            session['user_id'],
            razorpay_order_id,
            payment_id,
            total_amount,
            'PAID',
            address['full_name'],
            address['mobile'],
            address['house_no'],
            address['area'],
            address['city'],
            address['state'],
            address['pincode'],
            coupon_code,
            discount_amount,
            'Placed'
        ))

        order_db_id = cursor.lastrowid

        # Save order items & Reduce stock
        for pid in selected_ids:
            if pid in cart:
                item = cart[pid]
                cursor.execute("""
                    INSERT INTO order_items
                    (
                        order_id,
                        product_id,
                        product_name,
                        quantity,
                        price
                    )
                    VALUES (%s,%s,%s,%s,%s)
                """,
                (
                    order_db_id,
                    int(pid),
                    item['name'],
                    item['quantity'],
                    item['price']
                ))
                
                cursor.execute("""
                    UPDATE products
                    SET stock = GREATEST(0, stock - %s)
                    WHERE product_id = %s
                """, (item['quantity'], int(pid)))

        conn.commit()

        cursor.close()
        conn.close()

        # Clear only purchased items
        for pid in selected_ids:
            if pid in cart:
                del cart[pid]
        
        session['cart'] = cart
        session.pop('selected_cart_ids', None)
        session.pop('selected_address_id', None)
        session.pop('coupon_code', None)
        session.modified = True

        return redirect(
            f"/user/order-success/{order_db_id}"
        )

    except Exception as e:
        return str(e)
@app.route('/user/order-success/<int:order_id>')
def order_success(order_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM orders WHERE order_id=%s",
        (order_id,)
    )

    order = cursor.fetchone()

    cursor.execute(
        "SELECT * FROM order_items WHERE order_id=%s",
        (order_id,)
    )

    items = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/order_success.html",
        order=order,
        items=items
    )

# =================================================================
# MY ORDERS
# =================================================================
@app.route('/user/my-orders')
def my_orders():

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM orders
        WHERE user_id=%s
        ORDER BY created_at DESC
        """,
        (session['user_id'],)
    )

    orders = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/my_orders.html",
        orders=orders
    )

# =================================================================
# DOWNLOAD INVOICE
# =================================================================
@app.route('/user/download-invoice/<int:order_id>')
def download_invoice(order_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM orders
        WHERE order_id=%s
        AND user_id=%s
        """,
        (
            order_id,
            session['user_id']
        )
    )

    order = cursor.fetchone()

    cursor.execute(
        """
        SELECT *
        FROM order_items
        WHERE order_id=%s
        """,
        (order_id,)
    )

    items = cursor.fetchall()

    cursor.close()
    conn.close()

    html = render_template(
        "user/invoice.html",
        order=order,
        items=items
    )

    pdf = generate_pdf(html)

    response = make_response(
        pdf.getvalue()
    )

    response.headers[
        'Content-Type'
    ] = 'application/pdf'

    response.headers[
        'Content-Disposition'
    ] = (
        f'attachment; '
        f'filename=invoice_{order_id}.pdf'
    )

    return response

# =================================================================
# BUY NOW
# =================================================================
@app.route('/user/buy-now/<int:product_id>')
def buy_now(product_id):

    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM products WHERE product_id=%s",
        (product_id,)
    )

    product = cursor.fetchone()

    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/user/products')

    if product['stock'] <= 0:
        flash("Sorry, this product is currently out of stock!", "danger")
        return redirect('/user/products')

    # Clear existing cart
    session['cart'] = {}

    # Add only this product
    session['cart'][str(product_id)] = {
        'name': product['name'],
        'price': float(product['price']),
        'image': product['image'],
        'quantity': 1
    }

    session['selected_cart_ids'] = [str(product_id)]
    session.modified = True

    return redirect('/user/select-address')

@app.route('/user/add-address', methods=['GET','POST'])
def add_address():

    if 'user_id' not in session:
        return redirect('/user-login')

    if request.method == 'POST':

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO addresses
        (
            user_id,
            full_name,
            mobile,
            house_no,
            area,
            city,
            state,
            pincode,
            address_type
        )
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            session['user_id'],
            request.form['full_name'],
            request.form['mobile'],
            request.form['house_no'],
            request.form['area'],
            request.form['city'],
            request.form['state'],
            request.form['pincode'],
            request.form['address_type']
        ))

        conn.commit()

        cursor.close()
        conn.close()

        flash("Address Added Successfully","success")

        if session.get('selected_cart_ids'):
            return redirect('/user/select-address')
        return redirect('/user/my-addresses')

    return render_template(
        'user/add_address.html'
    )

@app.route('/user/my-addresses')
def my_addresses():

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM addresses
        WHERE user_id=%s
        """,
        (session['user_id'],)
    )

    addresses = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        'user/my_addresses.html',
        addresses=addresses
    )

@app.route('/user/select-address')
def select_address():

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM addresses
        WHERE user_id=%s
        """,
        (session['user_id'],)
    )

    addresses = cursor.fetchall()

    cursor.close()
    conn.close()

    if not addresses:
        flash("Please add a delivery address first.", "warning")
        return redirect('/user/add-address')

    return render_template(
        'user/select_address.html',
        addresses=addresses
    )

@app.route('/user/use-address/<int:address_id>')
def use_address(address_id):

    session['selected_address_id'] = address_id

    return redirect('/user/pay')
    
    

# =================================================================
# ADDRESS EDIT & DELETE (FEATURE 1)
# =================================================================
@app.route('/user/edit-address/<int:address_id>', methods=['GET', 'POST'])
def edit_address(address_id):
    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        cursor.execute("""
            UPDATE addresses
            SET full_name=%s, mobile=%s, house_no=%s, area=%s, city=%s, state=%s, pincode=%s, address_type=%s
            WHERE address_id=%s AND user_id=%s
        """, (
            request.form['full_name'],
            request.form['mobile'],
            request.form['house_no'],
            request.form['area'],
            request.form['city'],
            request.form['state'],
            request.form['pincode'],
            request.form['address_type'],
            address_id,
            session['user_id']
        ))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Address Updated Successfully", "success")
        if session.get('selected_cart_ids'):
            return redirect('/user/select-address')
        return redirect('/user/my-addresses')

    cursor.execute("SELECT * FROM addresses WHERE address_id=%s AND user_id=%s", (address_id, session['user_id']))
    address = cursor.fetchone()
    cursor.close()
    conn.close()

    if not address:
        flash("Address not found!", "danger")
        return redirect('/user/my-addresses')

    return render_template('user/edit_address.html', address=address)

@app.route('/user/delete-address/<int:address_id>')
def delete_address(address_id):
    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM addresses WHERE address_id=%s AND user_id=%s", (address_id, session['user_id']))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Address Deleted Successfully", "success")
    if session.get('selected_address_id') == address_id:
        session.pop('selected_address_id', None)

    return redirect('/user/my-addresses')

# =================================================================
# ORDER DETAILS (FEATURE 1)
# =================================================================
@app.route('/user/order-details/<int:order_id>')
def order_details(order_id):
    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM orders WHERE order_id=%s AND user_id=%s",
        (order_id, session['user_id'])
    )
    order = cursor.fetchone()

    if not order:
        cursor.close()
        conn.close()
        flash("Order not found!", "danger")
        return redirect('/user/my-orders')

    cursor.execute(
        "SELECT * FROM order_items WHERE order_id=%s",
        (order_id,)
    )
    items = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/order_details.html",
        order=order,
        items=items
    )

# =================================================================
# CHECKBOX SELECTION CHECKOUT (FEATURE 2)
# =================================================================
@app.route('/user/checkout', methods=['POST'])
def user_checkout():
    if 'user_id' not in session:
        return redirect('/user-login')

    selected_pids = request.form.getlist('selected_products')
    if not selected_pids:
        flash("Please select at least one item to checkout.", "warning")
        return redirect('/user/cart')

    cart = session.get('cart', {})
    valid_pids = []
    for pid in selected_pids:
        if pid in cart:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT stock FROM products WHERE product_id = %s", (int(pid),))
            prod = cursor.fetchone()
            cursor.close()
            conn.close()

            if prod and prod['stock'] < cart[pid]['quantity']:
                flash(f"Insufficient stock for {cart[pid]['name']}. Available: {prod['stock']}.", "danger")
                return redirect('/user/cart')
            valid_pids.append(pid)

    if not valid_pids:
        flash("Please select valid products.", "warning")
        return redirect('/user/cart')

    session['selected_cart_ids'] = valid_pids
    session.modified = True

    return redirect('/user/select-address')

# =================================================================
# COUPON APPLICATION (FEATURE 12)
# =================================================================
@app.route('/user/apply-coupon', methods=['POST'])
def apply_coupon():
    if 'user_id' not in session:
        return redirect('/user-login')

    code = request.form.get('coupon_code', '').strip().upper()
    if not code:
        flash("Please enter a coupon code.", "danger")
        return redirect('/user/pay')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM coupons WHERE code=%s AND active=1", (code,))
    coupon = cursor.fetchone()
    cursor.close()
    conn.close()

    if not coupon:
        flash("Invalid or inactive coupon code.", "danger")
        return redirect('/user/pay')

    cart = session.get('cart', {})
    selected_ids = session.get('selected_cart_ids', [])
    if not selected_ids:
        selected_ids = list(cart.keys())

    subtotal = 0.0
    for pid in selected_ids:
        if pid in cart:
            subtotal += cart[pid]['price'] * cart[pid]['quantity']

    if subtotal < float(coupon['min_cart_amount']):
        flash(f"Coupon {code} requires a minimum subtotal of ₹{coupon['min_cart_amount']}.", "danger")
        return redirect('/user/pay')

    session['coupon_code'] = code
    session.modified = True
    flash(f"Coupon {code} applied successfully!", "success")
    return redirect('/user/pay')

@app.route('/user/remove-coupon')
def remove_coupon():
    session.pop('coupon_code', None)
    flash("Coupon removed.", "info")
    return redirect('/user/pay')

# =================================================================
# WISHLIST (FEATURE 7)
# =================================================================
@app.route('/user/wishlist')
def view_wishlist():
    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT w.wishlist_id, p.* 
        FROM wishlist w
        JOIN products p ON w.product_id = p.product_id
        WHERE w.user_id = %s
        ORDER BY w.created_at DESC
    """, (session['user_id'],))
    wishlist_items = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("user/wishlist.html", wishlist_items=wishlist_items)

@app.route('/user/wishlist/add/<int:product_id>')
def add_to_wishlist(product_id):
    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO wishlist (user_id, product_id) VALUES (%s, %s)",
            (session['user_id'], product_id)
        )
        conn.commit()
        flash("Added to Wishlist!", "success")
    except mysql.connector.Error as err:
        flash("Product is already in your wishlist!", "info")
    finally:
        cursor.close()
        conn.close()

    return redirect(request.referrer or '/user/products')

@app.route('/user/wishlist/remove/<int:product_id>')
def remove_from_wishlist(product_id):
    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM wishlist WHERE user_id=%s AND product_id=%s",
        (session['user_id'], product_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

    flash("Removed from Wishlist!", "success")
    return redirect('/user/wishlist')

@app.route('/user/wishlist/move-to-cart/<int:product_id>')
def move_to_cart(product_id):
    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products WHERE product_id=%s", (product_id,))
    product = cursor.fetchone()

    if not product:
        cursor.close()
        conn.close()
        flash("Product not found!", "danger")
        return redirect('/user/wishlist')

    if product['stock'] <= 0:
        cursor.close()
        conn.close()
        flash("This product is currently out of stock!", "danger")
        return redirect('/user/wishlist')

    cursor.execute(
        "DELETE FROM wishlist WHERE user_id=%s AND product_id=%s",
        (session['user_id'], product_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']
    pid = str(product_id)
    if pid in cart:
        cart[pid]['quantity'] += 1
    else:
        cart[pid] = {
            'name': product['name'],
            'price': float(product['price']),
            'image': product['image'],
            'quantity': 1
        }
    session['cart'] = cart
    session.modified = True

    flash("Moved to Cart!", "success")
    return redirect('/user/cart')

# =================================================================
# SUBMIT REVIEWS (FEATURE 6)
# =================================================================
@app.route('/user/product/<int:product_id>/review', methods=['POST'])
def submit_review(product_id):
    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    rating = request.form.get('rating')
    review_text = request.form.get('review_text', '').strip()

    if not rating or not rating.isdigit() or int(rating) < 1 or int(rating) > 5:
        flash("Please provide a valid star rating (1-5).", "danger")
        return redirect(f'/user/product/{product_id}')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO reviews (product_id, user_id, rating, review_text)
        VALUES (%s, %s, %s, %s)
    """, (product_id, session['user_id'], int(rating), review_text))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Thank you for your review!", "success")
    return redirect(f'/user/product/{product_id}')

# =================================================================
# USER PROFILE UPDATE (FEATURE 8)
# =================================================================
@app.route('/user/profile', methods=['GET', 'POST'])
def user_profile():
    if 'user_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/user-login')

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        new_image = request.files.get('profile_image')

        cursor.execute("SELECT * FROM users WHERE user_id=%s", (user_id,))
        user = cursor.fetchone()

        old_image_name = user.get('profile_image')

        if password.strip():
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        else:
            hashed_password = user['password']

        if new_image and new_image.filename != "":
            filename = secure_filename(new_image.filename)
            user_profile_dir = 'static/uploads/user_profiles'
            if not os.path.exists(user_profile_dir):
                os.makedirs(user_profile_dir)

            image_path = os.path.join(user_profile_dir, filename)
            new_image.save(image_path)

            if old_image_name:
                old_image_path = os.path.join(user_profile_dir, old_image_name)
                if os.path.exists(old_image_path):
                    os.remove(old_image_path)
            final_image_name = filename
        else:
            final_image_name = old_image_name

        cursor.execute("""
            UPDATE users
            SET name=%s, email=%s, password=%s, profile_image=%s
            WHERE user_id=%s
        """, (name, email, hashed_password, final_image_name, user_id))
        conn.commit()

        session['user_name'] = name
        session['user_email'] = email
        flash("Profile Updated Successfully!", "success")

        cursor.close()
        conn.close()
        return redirect('/user/profile')

    cursor.execute("SELECT * FROM users WHERE user_id=%s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    return render_template("user/user_profile.html", user=user)

# =================================================================
# ADMIN ORDERS & USERS (FEATURE 9)
# =================================================================
@app.route('/admin/orders')
def admin_orders():
    if 'admin_id' not in session:
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT o.*, u.name as user_name, u.email as user_email
        FROM orders o
        JOIN users u ON o.user_id = u.user_id
        ORDER BY o.created_at DESC
    """)
    orders = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("admin/admin_orders.html", orders=orders)

@app.route('/admin/order/update-status/<int:order_id>', methods=['POST'])
def admin_update_order_status(order_id):
    if 'admin_id' not in session:
        return redirect('/admin-login')

    new_status = request.form.get('order_status')
    if new_status not in ['Placed', 'Packed', 'Shipped', 'Delivered', 'Cancelled']:
        flash("Invalid status value.", "danger")
        return redirect('/admin/orders')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if new_status == 'Cancelled':
        cursor.execute("SELECT order_status FROM orders WHERE order_id = %s", (order_id,))
        curr = cursor.fetchone()
        if curr and curr['order_status'] != 'Cancelled':
            cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,))
            items = cursor.fetchall()
            for item in items:
                cursor.execute("UPDATE products SET stock = stock + %s WHERE product_id = %s", (item['quantity'], item['product_id']))

    cursor.execute("UPDATE orders SET order_status=%s WHERE order_id=%s", (new_status, order_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Order status updated successfully!", "success")
    return redirect('/admin/orders')

@app.route('/admin/users')
def admin_users():
    if 'admin_id' not in session:
        return redirect('/admin-login')

    search = request.args.get('search', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if search:
        cursor.execute("SELECT * FROM users WHERE name LIKE %s OR email LIKE %s ORDER BY user_id DESC", ('%'+search+'%', '%'+search+'%'))
    else:
        cursor.execute("SELECT * FROM users ORDER BY user_id DESC")
    users = cursor.fetchall()

    cursor.close()
    conn.close()
    return render_template("admin/admin_users.html", users=users)

# =================================================================
# USER ORDER CANCELLATION (FEATURE 5)
# =================================================================
@app.route('/user/order/cancel/<int:order_id>')
def user_cancel_order(order_id):
    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM orders WHERE order_id=%s AND user_id=%s", (order_id, session['user_id']))
    order = cursor.fetchone()

    if not order:
        cursor.close()
        conn.close()
        flash("Order not found!", "danger")
        return redirect('/user/my-orders')

    if order['order_status'] not in ['Placed', 'Packed']:
        cursor.close()
        conn.close()
        flash("This order cannot be cancelled as it is already " + order['order_status'], "danger")
        return redirect('/user/my-orders')

    cursor.execute("UPDATE orders SET order_status = 'Cancelled' WHERE order_id = %s", (order_id,))

    cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,))
    items = cursor.fetchall()
    for item in items:
        cursor.execute("UPDATE products SET stock = stock + %s WHERE product_id = %s", (item['quantity'], item['product_id']))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Order Cancelled successfully. Money will be refunded shortly.", "success")
    return redirect('/user/my-orders')

# =================================================================
# LIVE SEARCH SUGGESTIONS (FEATURE 11)
# =================================================================
@app.route('/api/search-suggestions')
def search_suggestions():
    q = request.args.get('q', '')
    if not q:
        return {'suggestions': []}

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT product_id, name, category, price, image FROM products WHERE name LIKE %s OR category LIKE %s LIMIT 6",
        ('%'+q+'%', '%'+q+'%')
    )
    products = cursor.fetchall()
    cursor.close()
    conn.close()

    # Convert Decimal values to float for JSON serialization
    for p in products:
        if 'price' in p and p['price'] is not None:
            p['price'] = float(p['price'])

    return jsonify({'suggestions': products})


# -------------------- RUN --------------------
if __name__ == "__main__":
    app.run(debug=True)
