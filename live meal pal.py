import calendar
from datetime import date, datetime
import hashlib
import hmac
import os
import secrets
import sqlite3
import streamlit as st

st.set_page_config(page_title='MealPal | Home Chef Marketplace', layout='wide')

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(APP_DIR, 'mealconnect_pro.db')
PLANS = {'1 Month': 1999, '3 Months': 5999, '6 Months': 9997, '1 Year': 21899}
PLAN_MONTHS = {'1 Month': 1, '3 Months': 3, '6 Months': 6, '1 Year': 12}
STATUSES = [
    'Received',
    'Preparing',
    'Ready',
    'Out for delivery',
    'Completed',
    'Cancelled',
]
APP_NAME = 'MealPal'
TEAL = '#0f8b8d'
ORANGE = '#f28c28'


def get_db():
  conn = sqlite3.connect(DB_NAME, check_same_thread=False)
  conn.row_factory = sqlite3.Row
  conn.execute('PRAGMA foreign_keys=ON')
  return conn


def stamp():
  return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def money(value):
  return f'₹{float(value):,.2f}'


def make_ref():
  return 'MC-' + secrets.token_hex(4).upper()


def hash_password(password, salt=None):
  salt = salt or os.urandom(16)
  digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 180000).hex()
  return salt.hex(), digest


def verify_password(password, salt, digest):
  return hmac.compare_digest(
      hash_password(password, bytes.fromhex(salt))[1], digest
  )


def init_database():
  db = get_db()
  db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL,
        email TEXT UNIQUE COLLATE NOCASE NOT NULL, phone TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL, digest TEXT NOT NULL, role TEXT NOT NULL,
        kitchen TEXT, cuisine TEXT, city TEXT, address TEXT, created TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS meals(
        id INTEGER PRIMARY KEY, seller_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        name TEXT NOT NULL, category TEXT, cuisine TEXT, description TEXT,
        price REAL NOT NULL, available INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS subscriptions(
        id INTEGER PRIMARY KEY, buyer_id INTEGER NOT NULL REFERENCES users(id),
        plan TEXT NOT NULL, amount REAL NOT NULL, start_date TEXT NOT NULL,
        end_date TEXT NOT NULL, status TEXT NOT NULL, payment_id INTEGER
    );
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY, buyer_id INTEGER NOT NULL REFERENCES users(id),
        seller_id INTEGER NOT NULL REFERENCES users(id), total REAL NOT NULL,
        delivery_address TEXT, instructions TEXT, party_size INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL, created TEXT NOT NULL, payment_status TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        meal_id INTEGER, meal_name TEXT NOT NULL, price REAL NOT NULL, qty INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS payments(
        id INTEGER PRIMARY KEY, txn_ref TEXT UNIQUE NOT NULL,
        payer_id INTEGER REFERENCES users(id), payee_id INTEGER REFERENCES users(id),
        amount REAL NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL,
        created TEXT NOT NULL, order_id INTEGER REFERENCES orders(id),
        subscription_id INTEGER REFERENCES subscriptions(id), note TEXT
    );
    CREATE TABLE IF NOT EXISTS refunds(
        id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
        buyer_id INTEGER NOT NULL REFERENCES users(id), amount REAL NOT NULL,
        reason TEXT, status TEXT NOT NULL, created TEXT NOT NULL, processed TEXT
    );
    CREATE TABLE IF NOT EXISTS addresses(
        id INTEGER PRIMARY KEY, buyer_id INTEGER NOT NULL REFERENCES users(id),
        address TEXT NOT NULL, city TEXT NOT NULL, pincode TEXT NOT NULL,
        is_default INTEGER DEFAULT 1
    );
    """)
  db.commit()

  # Auto-create your exact accounts and dishes if the database resets
  user_count = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
  if user_count == 0:
    b_salt, b_digest = hash_password('niti@1234')
    cur_b = db.execute(
        """INSERT INTO users(name,email,phone,salt,digest,role,city,address,created)
        VALUES(?,?,?,?,?,?,?,?,?)""",
        (
            'Niti',
            'n@gmail.com',
            '9876543210',
            b_salt,
            b_digest,
            'Buyer',
            'Faridabad',
            'Sector 15, Faridabad',
            stamp(),
        ),
    )
    db.execute(
        'INSERT INTO addresses(buyer_id,address,city,pincode) VALUES(?,?,?,?)',
        (cur_b.lastrowid, 'Sector 15, Faridabad', 'Faridabad', '121007'),
    )

    s_salt, s_digest = hash_password('7777777777')
    cur_s = db.execute(
        """INSERT INTO users(name,email,phone,salt,digest,role,kitchen,cuisine,city,address,created)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (
            'Chef Meera',
            'm@gmail.com',
            '7777777777',
            s_salt,
            s_digest,
            'Seller',
            "Meera's Home Kitchen",
            'North Indian, Ghar ka Khana',
            'Faridabad',
            'Sector 21C, Faridabad',
            stamp(),
        ),
    )
    seller_id = cur_s.lastrowid

    db.execute(
        """INSERT INTO subscriptions(buyer_id,plan,amount,start_date,end_date,status)
        VALUES(?,?,?,?,?,?)""",
        (
            seller_id,
            '6 Months',
            9997,
            str(date.today()),
            '2027-06-30',
            'Active',
        ),
    )

    sample_meals = [
        (
            seller_id,
            'Homestyle Paneer Thali',
            'North Indian',
            'Shahi Paneer, Dal Makhani, 4 Roti, Rice & Salad',
            180.0,
        ),
        (
            seller_id,
            'Rajma Chawal Bowl',
            'Punjabi',
            'Slow-cooked Punjabi rajma with steamed basmati rice and mint chutney',
            130.0,
        ),
        (
            seller_id,
            'Stuffed Aloo Paratha Combo',
            'North Indian',
            '2 whole-wheat parathas served with fresh curd and homemade pickle',
            110.0,
        ),
    ]
    db.executemany(
        'INSERT INTO meals(seller_id,name,cuisine,description,price)'
        ' VALUES(?,?,?,?,?)',
        sample_meals,
    )
    db.commit()
  db.close()


init_database()


# --- Helper Functions ---
def register_user(data, role):
  db = get_db()
  salt, digest = hash_password(data['password'])
  cur = db.execute(
      """INSERT INTO users
        (name,email,phone,salt,digest,role,kitchen,cuisine,city,address,created)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
      (
          data['name'],
          data['email'],
          data['phone'],
          salt,
          digest,
          role,
          data.get('kitchen'),
          data.get('cuisine'),
          data.get('city'),
          data.get('address'),
          stamp(),
      ),
  )
  user_id = cur.lastrowid
  if role == 'Buyer':
    db.execute(
        'INSERT INTO addresses(buyer_id,address,city,pincode) VALUES(?,?,?,?)',
        (user_id, data['address'], data['city'], data['pin']),
    )
  db.commit()
  user = dict(db.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone())
  db.close()
  return user


def login_user(identifier, password, role):
  db = get_db()
  user = db.execute(
      'SELECT * FROM users WHERE (email=? COLLATE NOCASE OR phone=?) AND role=?',
      (identifier, identifier, role),
  ).fetchone()
  db.close()
  if user and verify_password(password, user['salt'], user['digest']):
    return dict(user)
  return None


def add_payment(
    payer,
    payee,
    amount,
    kind,
    note='',
    order_id=None,
    subscription_id=None,
    status='Success',
):
  db = get_db()
  txn = make_ref()
  cur = db.execute(
      """INSERT INTO payments
        (txn_ref,payer_id,payee_id,amount,kind,status,created,order_id,subscription_id,note)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
      (
          txn,
          payer,
          payee,
          amount,
          kind,
          status,
          stamp(),
          order_id,
          subscription_id,
          note,
      ),
  )
  db.commit()
  pid = cur.lastrowid
  db.close()
  return pid, txn


def purchase_seller_membership(user_id, plan):
  db = get_db()
  start = date.today()
  months = PLAN_MONTHS[plan]
  month_index = start.month - 1 + months
  year = start.year + month_index // 12
  month = month_index % 12 + 1
  end = start.replace(
      year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1])
  )
  cur = db.execute(
      """INSERT INTO subscriptions
        (buyer_id,plan,amount,start_date,end_date,status) VALUES(?,?,?,?,?,?)""",
      (user_id, plan, PLANS[plan], str(start), str(end), 'Active'),
  )
  sub_id = cur.lastrowid
  db.commit()
  db.close()
  payment_id, txn = add_payment(
      user_id,
      None,
      PLANS[plan],
      'Seller membership',
      plan,
      subscription_id=sub_id,
  )
  db = get_db()
  db.execute(
      'UPDATE subscriptions SET payment_id=? WHERE id=?', (payment_id, sub_id)
  )
  db.commit()
  db.close()
  return txn, end


def active_membership(user_id):
  db = get_db()
  row = db.execute(
      "SELECT * FROM subscriptions WHERE buyer_id=? AND status='Active' AND"
      " end_date>=date('now') ORDER BY end_date DESC LIMIT 1",
      (user_id,),
  ).fetchone()
  db.close()
  return dict(row) if row else None


def get_meals(seller_id=None):
  db = get_db()
  query = """SELECT m.*,u.name AS chef,u.kitchen,u.city
               FROM meals m JOIN users u ON u.id=m.seller_id"""
  if seller_id is None:
    rows = db.execute(
        query + ' WHERE m.available=1 ORDER BY u.name,m.name'
    ).fetchall()
  else:
    rows = db.execute(
        query + ' WHERE m.seller_id=? ORDER BY m.id DESC', (seller_id,)
    ).fetchall()
  db.close()
  return [dict(r) for r in rows]


def get_orders(user_id, role):
  db = get_db()
  column = 'buyer_id' if role == 'Buyer' else 'seller_id'
  rows = db.execute(
      f"""SELECT o.*,b.name AS buyer,s.name AS seller FROM orders o
        JOIN users b ON b.id=o.buyer_id JOIN users s ON s.id=o.seller_id
        WHERE o.{column}=? ORDER BY o.id DESC""",
      (user_id,),
  ).fetchall()
  db.close()
  return [dict(r) for r in rows]


def get_payments(user_id, role):
  db = get_db()
  if role == 'Buyer':
    rows = db.execute(
        """SELECT p.*,u.name AS other FROM payments p
            LEFT JOIN users u ON u.id=p.payee_id WHERE p.payer_id=? ORDER BY p.id DESC""",
        (user_id,),
    ).fetchall()
  else:
    rows = db.execute(
        """SELECT p.*,u.name AS other FROM payments p
            LEFT JOIN users u ON u.id=p.payer_id WHERE p.payee_id=? ORDER BY p.id DESC""",
        (user_id,),
    ).fetchall()
  db.close()
  return [dict(r) for r in rows]


# --- Session State Setup ---
if 'user' not in st.session_state:
  st.session_state.user = None
if 'role' not in st.session_state:
  st.session_state.role = None
if 'cart' not in st.session_state:
  st.session_state.cart = {}


def render_brand_header(subtitle):
  st.markdown(
      f"<h1 style='margin-bottom:0;'><span style='color:{TEAL};'>Meal</span>"
      f"<span style='color:{ORANGE};'>Pal</span></h1>"
      f"<p style='color:#60766b; margin-top:0;'>{subtitle}</p>",
      unsafe_allow_html=True,
  )


# --- Authentication Screens ---
def show_auth():
  render_brand_header('Fresh home-style food from local home chefs')

  st.info(
      '**Saved Competition Accounts:**  \n'
      '• **Buyer:** `n@gmail.com` | Password: `niti@1234`  \n'
      '• **Seller / Home Chef:** `m@gmail.com` | Password: `7777777777`'
  )

  tab_login, tab_reg_buyer, tab_reg_seller = st.tabs(
      ['Login', 'Register as Buyer', 'Register as Seller / Home Chef']
  )

  with tab_login:
    with st.form('login_form'):
      role_choice = st.selectbox('Login as', ['Buyer', 'Seller / Home Chef'])
      identifier = st.text_input(
          'Email or mobile number', value='n@gmail.com'
      )
      password = st.text_input(
          'Password', type='password', value='niti@1234'
      )
      submitted = st.form_submit_button('Login', type='primary')
      if submitted:
        role = 'Seller' if role_choice.startswith('Seller') else 'Buyer'
        user = login_user(identifier.strip(), password, role)
        if user:
          st.session_state.user = user
          st.session_state.role = role
          st.session_state.cart = {}
          st.rerun()
        else:
          st.error('Check your email/mobile, password, and account type.')
    st.caption('Payments are simulated; no real money is transferred.')

  with tab_reg_buyer:
    with st.form('reg_buyer_form'):
      name = st.text_input('Full name*')
      email = st.text_input('Email address*')
      phone = st.text_input('Mobile number*')
      password = st.text_input('Password (min. 8 characters)*', type='password')
      confirm = st.text_input('Confirm password*', type='password')
      address = st.text_input('Full address*')
      city = st.text_input('City*')
      pin = st.text_input('PIN code*')
      if st.form_submit_button('Create Buyer Account', type='primary'):
        data = {
            'name': name.strip(),
            'email': email.strip(),
            'phone': phone.strip(),
            'password': password,
            'confirm': confirm,
            'address': address.strip(),
            'city': city.strip(),
            'pin': pin.strip(),
        }
        validate_and_register(data, 'Buyer')

  with tab_reg_seller:
    with st.form('reg_seller_form'):
      name = st.text_input('Full name*')
      email = st.text_input('Email address*')
      phone = st.text_input('Mobile number*')
      password = st.text_input('Password (min. 8 characters)*', type='password')
      confirm = st.text_input('Confirm password*', type='password')
      kitchen = st.text_input('Kitchen / business name*')
      cuisine = st.text_input('Cuisine specialities')
      city = st.text_input('City*')
      address = st.text_input('Full address*')
      plan = st.selectbox(
          'Seller membership plan',
          list(PLANS.keys()),
          index=2,
          format_func=lambda p: f'{p} — {money(PLANS[p])}',
      )
      if st.form_submit_button('Create Seller Account', type='primary'):
        data = {
            'name': name.strip(),
            'email': email.strip(),
            'phone': phone.strip(),
            'password': password,
            'confirm': confirm,
            'kitchen': kitchen.strip(),
            'cuisine': cuisine.strip(),
            'city': city.strip(),
            'address': address.strip(),
        }
        validate_and_register(data, 'Seller', plan)


def validate_and_register(data, role, plan=None):
  required = [k for k in data if k != 'cuisine']
  if any(not data[k] for k in required):
    st.warning('Please complete all required fields.')
    return
  if '@' not in data['email'] or '.' not in data['email'].split('@')[-1]:
    st.warning('Enter a valid email address.')
    return
  if not data['phone'].isdigit() or len(data['phone']) < 10:
    st.warning('Enter at least 10 digits for mobile number.')
    return
  if len(data['password']) < 8:
    st.warning('Password must be at least 8 characters.')
    return
  if data['password'] != data['confirm']:
    st.warning('Passwords do not match.')
    return
  try:
    user = register_user(data, role)
    st.session_state.user = user
    st.session_state.role = role
    st.session_state.cart = {}
    if role == 'Seller' and plan:
      txn, end = purchase_seller_membership(user['id'], plan)
      st.success(
          f'Seller account created! Membership: {plan} (Valid until {end}).'
          f' Demo Ref: {txn}'
      )
    else:
      st.success('Buyer account created successfully!')
    st.rerun()
  except sqlite3.IntegrityError:
    st.error('Email or mobile number is already registered.')


# --- Buyer Dashboard ---
def show_buyer_dashboard():
  user = st.session_state.user
  col1, col2 = st.columns([5, 1])
  with col1:
    render_brand_header(f"Buyer Dashboard | Welcome, {user['name']}")
  with col2:
    if st.button('Logout'):
      st.session_state.user = None
      st.session_state.role = None
      st.session_state.cart = {}
      st.rerun()

  tab_shop, tab_orders, tab_payments = st.tabs(
      ['Find Home Chefs & Meals', 'My Orders', 'Payment History']
  )

  with tab_shop:
    st.caption(
        'Select meals and add them to your cart. A cart can contain meals from'
        ' one home chef at a time.'
    )
    search_term = st.text_input(
        'Search food by meal name, chef, kitchen, cuisine, or city'
    ).strip().lower()
    meals = get_meals()
    filtered_meals = [
        m
        for m in meals
        if not search_term
        or search_term
        in ' '.join(
            str(m[k] or '')
            for k in ('name', 'chef', 'kitchen', 'cuisine', 'city', 'description')
        ).lower()
    ]

    if not filtered_meals:
      st.info('No meals available matching your search right now.')
    else:
      for m in filtered_meals:
        with st.container(border=True):
          c1, c2, c3 = st.columns([4, 2, 2])
          with c1:
            st.markdown(f"**{m['name']}** — {money(m['price'])}")
            st.caption(
                f"Chef: {m['chef']} ({m['kitchen'] or 'Home Kitchen'}) |"
                f" Cuisine: {m['cuisine'] or 'General'} | City: {m['city'] or 'N/A'}"
            )
            if m['description']:
              st.write(m['description'])
          with c2:
            qty = st.number_input(
                'Qty', min_value=1, max_value=99, value=1, key=f"qty_{m['id']}"
            )
          with c3:
            st.write('')
            if st.button('Add to Cart', key=f"add_{m['id']}"):
              cart = st.session_state.cart
              if cart and cart.get('seller') != m['seller_id']:
                st.warning(
                    'Please checkout or clear your current chef’s cart before'
                    ' adding meals from another chef.'
                )
              else:
                cart['seller'] = m['seller_id']
                items = cart.setdefault('items', {})
                if m['id'] in items:
                  items[m['id']]['qty'] += qty
                else:
                  items[m['id']] = {
                      'name': m['name'],
                      'price': m['price'],
                      'qty': qty,
                  }
                st.success(f"Added {qty} × {m['name']} to cart!")
                st.rerun()

    st.divider()
    st.subheader('Your Cart & Checkout')
    cart = st.session_state.cart
    if not cart.get('items'):
      st.info('Your cart is empty.')
    else:
      total = 0.0
      for meal_id, item in list(cart['items'].items()):
        subtotal = item['price'] * item['qty']
        total += subtotal
        cc1, cc2, cc3, cc4 = st.columns([4, 2, 2, 1])
        cc1.write(f"**{item['name']}** ({money(item['price'])} each)")
        cc2.write(f"Qty: {item['qty']}")
        cc3.write(f'Subtotal: {money(subtotal)}')
        if cc4.button('Remove', key=f'rem_{meal_id}'):
          cart['items'].pop(meal_id, None)
          if not cart['items']:
            st.session_state.cart = {}
          st.rerun()

      st.markdown(f'### Total: {money(total)}')
      with st.form('checkout_form'):
        del_address = st.text_input(
            'Delivery address*', value=user.get('address') or ''
        )
        instructions = st.text_input('Cooking / delivery instructions')
        party_size = st.number_input(
            'Number of people', min_value=1, max_value=50, value=1
        )
        pay_method = st.radio(
            'Select payment method',
            ['Cash on Delivery', 'UPI', 'Debit / Credit Card', 'Net Banking'],
        )
        st.caption('UPI, card, and net-banking payments are demo simulations.')
        if st.form_submit_button('Confirm Order & Pay', type='primary'):
          if not del_address.strip():
            st.warning('Please enter a delivery address.')
          else:
            db = get_db()
            seller_id = cart['seller']
            pay_status = (
                'Pending (Cash on Delivery)'
                if pay_method == 'Cash on Delivery'
                else 'Paid'
            )
            cur = db.execute(
                """INSERT INTO orders
                (buyer_id,seller_id,total,delivery_address,instructions,party_size,status,created,payment_status)
                VALUES(?,?,?,?,?,?,'Received',?,?)""",
                (
                    user['id'],
                    seller_id,
                    total,
                    del_address.strip(),
                    instructions.strip(),
                    party_size,
                    stamp(),
                    pay_status,
                ),
            )
            order_id = cur.lastrowid
            for m_id, it in cart['items'].items():
              db.execute(
                  """INSERT INTO order_items(order_id,meal_id,meal_name,price,qty)
                    VALUES(?,?,?,?,?)""",
                  (order_id, m_id, it['name'], it['price'], it['qty']),
              )
            db.commit()
            db.close()
            p_state = (
                'Pending' if pay_method == 'Cash on Delivery' else 'Success'
            )
            _, txn = add_payment(
                user['id'],
                seller_id,
                total,
                'Meal order',
                f'Order #{order_id} | {pay_method}',
                order_id=order_id,
                status=p_state,
            )
            st.session_state.cart = {}
            st.success(
                f'Order #{order_id} placed! Amount: {money(total)} | Method:'
                f' {pay_method} | Ref: {txn}'
            )
            st.rerun()

  with tab_orders:
    orders = get_orders(user['id'], 'Buyer')
    if not orders:
      st.info('You have not placed any orders yet.')
    else:
      for o in orders:
        with st.container(border=True):
          st.markdown(
              f"**Order #{o['id']}** — Chef: {o['seller']} | Total:"
              f" {money(o['total'])} | Status: **{o['status']}**"
          )
          st.caption(
              f"People: {o['party_size']} | Payment: {o['payment_status']} |"
              f" Date: {o['created']}"
          )
          if o['status'] != 'Completed':
            with st.expander('Request Refund'):
              reason = st.text_input(
                  'Reason for refund', key=f"ref_reason_{o['id']}"
              )
              if st.button('Submit Refund Request', key=f"ref_btn_{o['id']}"):
                db = get_db()
                db.execute(
                    "INSERT INTO refunds(order_id,buyer_id,amount,reason,status,created)"
                    " VALUES(?,?,?,?,'Requested',?)",
                    (o['id'], user['id'], o['total'], reason, stamp()),
                )
                db.commit()
                db.close()
                st.success('Refund request sent to the home chef.')

  with tab_payments:
    payments = get_payments(user['id'], 'Buyer')
    if not payments:
      st.info('No payment history found.')
    else:
      st.dataframe(
          [
              {
                  'Transaction': p['txn_ref'],
                  'Type': p['kind'],
                  'Paid To': p['other'] or APP_NAME,
                  'Amount': money(p['amount']),
                  'Status': p['status'],
                  'Date': p['created'],
                  'Details': p['note'] or '',
              }
              for p in payments
          ],
          use_container_width=True,
      )


# --- Seller Dashboard ---
def show_seller_dashboard():
  user = st.session_state.user
  col1, col2 = st.columns([5, 1])
  with col1:
    render_brand_header(f"Seller Dashboard | Chef {user['name']}")
  with col2:
    if st.button('Logout'):
      st.session_state.user = None
      st.session_state.role = None
      st.session_state.cart = {}
      st.rerun()

  t_meals, t_orders, t_earnings, t_refunds, t_member = st.tabs(
      ['Manage Menu', 'Orders', 'Earnings', 'Refund Requests', 'Seller Membership']
  )

  with t_meals:
    with st.expander('Add a New Meal', expanded=True):
      with st.form('add_meal_form'):
        m_name = st.text_input('Meal name*')
        m_cuisine = st.text_input('Cuisine')
        m_price = st.number_input('Price (₹)*', min_value=1.0, step=10.0)
        m_desc = st.text_area('Description')
        if st.form_submit_button('Add Meal', type='primary'):
          if not m_name.strip():
            st.warning('Enter a meal name.')
          else:
            db = get_db()
            db.execute(
                """INSERT INTO meals(seller_id,name,category,cuisine,description,price)
                VALUES(?,?,?,?,?,?)""",
                (
                    user['id'],
                    m_name.strip(),
                    '',
                    m_cuisine.strip(),
                    m_desc.strip(),
                    m_price,
                ),
            )
            db.commit()
            db.close()
            st.success(f"Added '{m_name}' to your menu!")
            st.rerun()

    st.subheader('Your Menu Items')
    my_meals = get_meals(user['id'])
    if not my_meals:
      st.info('Your menu is currently empty.')
    else:
      for m in my_meals:
        with st.container(border=True):
          c1, c2 = st.columns([4, 1])
          c1.markdown(
              f"**{m['name']}** — {money(m['price'])} ({m['cuisine'] or 'General'})"
          )
          c1.caption(m['description'] or 'No description')
          if c2.button('Delete', key=f"del_meal_{m['id']}"):
            db = get_db()
            db.execute(
                'DELETE FROM meals WHERE id=? AND seller_id=?',
                (m['id'], user['id']),
            )
            db.commit()
            db.close()
            st.rerun()

  with t_orders:
    orders = get_orders(user['id'], 'Seller')
    if not orders:
      st.info('No orders received yet.')
    else:
      for o in orders:
        with st.container(border=True):
          c1, c2 = st.columns([3, 2])
          with c1:
            st.markdown(
                f"**Order #{o['id']}** from {o['buyer']} | Total:"
                f" {money(o['total'])}"
            )
            st.caption(
                f"People: {o['party_size']} | Current Status:"
                f" **{o['status']}** | Date: {o['created']}"
            )
          with c2:
            idx = STATUSES.index(o['status']) if o['status'] in STATUSES else 0
            new_status = st.selectbox(
                'Update Status', STATUSES, index=idx, key=f"stat_{o['id']}"
            )
            if st.button('Save Status', key=f"save_stat_{o['id']}"):
              db = get_db()
              db.execute(
                  'UPDATE orders SET status=? WHERE id=? AND seller_id=?',
                  (new_status, o['id'], user['id']),
              )
              db.commit()
              db.close()
              st.success('Order status updated!')
              st.rerun()

  with t_earnings:
    db = get_db()
    total = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM payments WHERE payee_id=? AND"
        " kind='Meal order' AND status='Success'",
        (user['id'],),
    ).fetchone()[0]
    db.close()
    st.metric('Total Recorded Earnings (Simulated)', money(total))
    payments = [
        p for p in get_payments(user['id'], 'Seller') if p['kind'] == 'Meal order'
    ]
    if payments:
      st.dataframe(
          [
              {
                  'Transaction': p['txn_ref'],
                  'Buyer': p['other'] or 'Buyer',
                  'Amount': money(p['amount']),
                  'Date': p['created'],
                  'Status': p['status'],
              }
              for p in payments
          ],
          use_container_width=True,
      )

  with t_refunds:
    db = get_db()
    rows = db.execute(
        """SELECT r.*,u.name AS buyer FROM refunds r
        JOIN orders o ON o.id=r.order_id JOIN users u ON u.id=r.buyer_id
        WHERE o.seller_id=? ORDER BY r.id DESC""",
        (user['id'],),
    ).fetchall()
    db.close()
    if not rows:
      st.info('No refund requests.')
    else:
      for r in rows:
        with st.container(border=True):
          st.markdown(
              f"**Request #{r['id']}** (Order #{r['order_id']}) — Buyer:"
              f" {r['buyer']} | Amount: {money(r['amount'])} | Status:"
              f" **{r['status']}**"
          )
          st.write(f"Reason: {r['reason']}")
          if r['status'] == 'Requested':
            b1, b2 = st.columns(2)
            if b1.button('Approve & Simulate Refund', key=f"app_ref_{r['id']}"):
              db = get_db()
              db.execute(
                  'UPDATE refunds SET status=?,processed=? WHERE id=?',
                  ('Refunded', stamp(), r['id']),
              )
              order = db.execute(
                  'SELECT * FROM orders WHERE id=?', (r['order_id'],)
              ).fetchone()
              db.execute(
                  "UPDATE payments SET status='Refunded' WHERE order_id=? AND"
                  " kind='Meal order'",
                  (r['order_id'],),
              )
              db.execute(
                  "UPDATE orders SET payment_status='Refunded' WHERE id=?",
                  (r['order_id'],),
              )
              db.commit()
              db.close()
              add_payment(
                  order['seller_id'],
                  r['buyer_id'],
                  r['amount'],
                  'Refund',
                  f"Refund for order #{r['order_id']}",
                  order_id=r['order_id'],
              )
              st.rerun()
            if b2.button('Decline Request', key=f"dec_ref_{r['id']}"):
              db = get_db()
              db.execute(
                  'UPDATE refunds SET status=?,processed=? WHERE id=?',
                  ('Declined', stamp(), r['id']),
              )
              db.commit()
              db.close()
              st.rerun()

  with t_member:
    sub = active_membership(user['id'])
    if sub:
      st.success(
          f"Active Plan: **{sub['plan']}** | Valid until: **{sub['end_date']}**"
      )
    else:
      st.warning('No active seller membership.')

    selected_plan = st.radio(
        'Choose a plan to renew or purchase:',
        list(PLANS.keys()),
        index=2,
        format_func=lambda p: f'{p} — {money(PLANS[p])}',
    )
    if st.button('Renew / Purchase Membership (Demo)', type='primary'):
      txn, end = purchase_seller_membership(user['id'], selected_plan)
      st.success(
          f'{selected_plan} membership active until {end}. Demo Transaction:'
          f' {txn}'
      )
      st.rerun()


# --- Main App Router ---
if st.session_state.user is None:
  show_auth()
elif st.session_state.role == 'Buyer':
  show_buyer_dashboard()
else:
  show_seller_dashboard()
