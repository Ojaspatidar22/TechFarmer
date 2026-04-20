import fastapi
import fastapi.middleware.cors
from contextlib import asynccontextmanager
import sqlite3
import os
import bcrypt
import jwt
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr
from typing import Optional
import json

# Database path
DB_PATH = "/tmp/techfarmer.db"
JWT_SECRET = os.environ.get("JWT_SECRET", "techfarmer-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"

# Pydantic Models
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

# Database initialization
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    conn = get_db()
    cursor = conn.cursor()
    
    # Create tables
    cursor.executescript('''
        -- Users table
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        -- Shops table
        CREATE TABLE IF NOT EXISTS shops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            phone TEXT,
            rating REAL DEFAULT 4.0,
            image_url TEXT
        );
        
        -- Products table
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            brand TEXT,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            unit TEXT DEFAULT 'kg',
            stock INTEGER DEFAULT 100,
            description TEXT,
            image_url TEXT,
            FOREIGN KEY (shop_id) REFERENCES shops(id)
        );
        
        -- Government Schemes table
        CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            eligibility TEXT,
            benefits TEXT,
            apply_link TEXT,
            category TEXT NOT NULL,
            deadline TEXT
        );
    ''')
    
    # Check if data already exists
    cursor.execute("SELECT COUNT(*) FROM shops")
    if cursor.fetchone()[0] == 0:
        seed_data(cursor)
    
    conn.commit()
    conn.close()

def seed_data(cursor):
    # Seed 10 shops near Indore
    shops = [
        ("Kisan Agro Store", "123 Vijay Nagar Main Road", "Indore", "0731-2551234", 4.5),
        ("Shri Ram Fertilizers", "45 Rajwada Square", "Indore", "0731-2421567", 4.3),
        ("Green Farm Supplies", "78 Palasia Road", "Indore", "0731-2541890", 4.7),
        ("Madhya Pradesh Agri Center", "MR-9 Ring Road", "Indore", "0731-2681234", 4.2),
        ("Farmers Choice", "Near Rau Circle", "Rau", "0731-2871456", 4.4),
        ("Indore Krishi Kendra", "Dewas Naka Junction", "Indore", "0731-2761789", 4.6),
        ("Bharat Agro Industries", "Main Market Mhow", "Mhow", "07324-251234", 4.1),
        ("Sarvodaya Fertilizers", "Khajrana Road", "Indore", "0731-2571234", 4.3),
        ("New India Farm Store", "Nipania Square", "Indore", "0731-2981567", 4.5),
        ("Malwa Agri Solutions", "Aerodrome Road", "Indore", "0731-2611890", 4.4)
    ]
    
    for shop in shops:
        cursor.execute(
            "INSERT INTO shops (name, address, city, phone, rating) VALUES (?, ?, ?, ?, ?)",
            shop
        )
    
    # Product categories with base prices
    product_templates = [
        ("Urea", "IFFCO", "Nitrogen Fertilizer", 300, "50kg bag", "High nitrogen content fertilizer for leafy growth"),
        ("DAP", "Coromandel", "Phosphate Fertilizer", 1350, "50kg bag", "Di-ammonium phosphate for root development"),
        ("NPK 10-26-26", "Tata Rallis", "Complex Fertilizer", 1250, "50kg bag", "Balanced nutrition for all crops"),
        ("Potash MOP", "IPL", "Potassium Fertilizer", 900, "50kg bag", "Muriate of potash for fruit quality"),
        ("Zinc Sulfate", "Zuari", "Micronutrient", 85, "1kg pack", "Essential micronutrient for cereals"),
        ("Organic Compost", "Local", "Organic Fertilizer", 200, "25kg bag", "100% organic compost for soil health"),
        ("Micronutrient Mix", "IFFCO", "Micronutrient", 450, "5kg pack", "Complete micronutrient solution"),
        ("Super Phosphate", "Paradeep", "Phosphate Fertilizer", 450, "50kg bag", "Single super phosphate for phosphorus"),
        ("Ammonium Sulfate", "RCF", "Nitrogen Fertilizer", 550, "50kg bag", "Nitrogen with sulfur for oilseeds"),
        ("Bio-Fertilizer", "NCOF", "Organic Fertilizer", 150, "1kg pack", "Rhizobium and PSB cultures")
    ]
    
    # Add products to each shop with slight price variations
    import random
    random.seed(42)  # For consistent seeding
    
    for shop_id in range(1, 11):
        for product in product_templates:
            # Add ±10% price variation
            base_price = product[3]
            price_variation = base_price * (0.9 + random.random() * 0.2)
            price = round(price_variation, 2)
            
            cursor.execute(
                """INSERT INTO products (shop_id, name, brand, category, price, unit, description) 
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (shop_id, product[0], product[1], product[2], price, product[4], product[5])
            )
    
    # Seed 10 government schemes
    schemes = [
        (
            "PM-KISAN",
            "Direct income support of Rs. 6000 per year to farmer families across India, paid in three equal installments of Rs. 2000 each.",
            "All land-holding farmer families with cultivable land",
            "Rs. 6,000 per year direct bank transfer",
            "https://pmkisan.gov.in",
            "subsidy",
            "Ongoing"
        ),
        (
            "Soil Health Card Scheme",
            "Provides soil health cards to farmers with information on nutrient status and recommendations for appropriate dosage of nutrients.",
            "All farmers with agricultural land",
            "Free soil testing and customized fertilizer recommendations",
            "https://soilhealth.dac.gov.in",
            "subsidy",
            "Ongoing"
        ),
        (
            "PM Fasal Bima Yojana",
            "Comprehensive crop insurance scheme providing financial support to farmers in case of crop failure due to natural calamities.",
            "All farmers growing notified crops in notified areas",
            "Insurance coverage up to Rs. 2 lakh per hectare, premium as low as 2%",
            "https://pmfby.gov.in",
            "insurance",
            "Seasonal enrollment"
        ),
        (
            "Kisan Credit Card",
            "Provides farmers with affordable credit for agricultural needs including purchase of fertilizers, seeds, and equipment.",
            "Farmers, sharecroppers, tenant farmers, and SHGs",
            "Credit up to Rs. 3 lakh at 4% interest rate with interest subvention",
            "https://www.pmkisan.gov.in/kcc",
            "loan",
            "Ongoing"
        ),
        (
            "National Mission on Sustainable Agriculture",
            "Promotes sustainable agricultural practices through soil health management, water use efficiency, and climate adaptation.",
            "All farmers practicing agriculture",
            "Subsidies on micro-irrigation, organic farming inputs, and training",
            "https://nmsa.dac.gov.in",
            "subsidy",
            "Ongoing"
        ),
        (
            "MP Mukhyamantri Kisan Kalyan Yojana",
            "State scheme providing additional financial assistance of Rs. 4000 per year to PM-KISAN beneficiaries in Madhya Pradesh.",
            "PM-KISAN beneficiaries in Madhya Pradesh",
            "Additional Rs. 4,000 per year on top of PM-KISAN benefits",
            "https://mpkrishi.mp.gov.in",
            "subsidy",
            "Ongoing"
        ),
        (
            "Fertilizer Subsidy Scheme",
            "Central government subsidizes fertilizers to make them affordable for farmers. Urea and other fertilizers sold at controlled prices.",
            "All farmers purchasing fertilizers",
            "Subsidized prices: Urea at Rs. 266.50/45kg, DAP at subsidized rates",
            "https://fert.nic.in",
            "free_fertilizer",
            "Ongoing"
        ),
        (
            "Paramparagat Krishi Vikas Yojana",
            "Promotes organic farming through cluster approach with financial assistance for organic inputs and certification.",
            "Farmers willing to adopt organic farming",
            "Rs. 50,000 per hectare over 3 years for organic farming",
            "https://pgsindia-ncof.gov.in",
            "subsidy",
            "Ongoing"
        ),
        (
            "Agriculture Infrastructure Fund",
            "Financing facility for investment in post-harvest management and community farming assets.",
            "Farmers, FPOs, PACS, Agri-entrepreneurs",
            "Loan up to Rs. 2 crore with 3% interest subvention",
            "https://agriinfra.dac.gov.in",
            "loan",
            "Until 2032-33"
        ),
        (
            "e-NAM",
            "Electronic National Agriculture Market - online trading platform for agricultural commodities.",
            "Farmers, traders, and buyers across India",
            "Better price discovery, transparent bidding, and reduced middlemen",
            "https://enam.gov.in",
            "market",
            "Ongoing"
        )
    ]
    
    for scheme in schemes:
        cursor.execute(
            """INSERT INTO schemes (name, description, eligibility, benefits, apply_link, category, deadline) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            scheme
        )

@asynccontextmanager
async def lifespan(app: fastapi.FastAPI):
    # Initialize database on startup
    init_database()
    yield

app = fastapi.FastAPI(lifespan=lifespan)

app.add_middleware(
    fastapi.middleware.cors.CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Helper functions
def create_token(user_id: int, email: str) -> str:
    payload = {
        "user_id": user_id,
        "email": email,
        "exp": datetime.utcnow() + timedelta(days=7)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# Health check
@app.get("/health")
async def health():
    return {"status": "ok", "service": "TechFarmer API"}

# Auth Routes
@app.post("/auth/signup", response_model=TokenResponse)
async def signup(user: UserCreate):
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute("SELECT id FROM users WHERE email = ?", (user.email,))
    if cursor.fetchone():
        conn.close()
        raise fastapi.HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password
    password_hash = bcrypt.hashpw(user.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Create user
    cursor.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        (user.name, user.email, password_hash)
    )
    conn.commit()
    
    user_id = cursor.lastrowid
    conn.close()
    
    # Create token
    token = create_token(user_id, user.email)
    
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse(id=user_id, name=user.name, email=user.email)
    )

@app.post("/auth/login", response_model=TokenResponse)
async def login(user: UserLogin):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id, name, email, password_hash FROM users WHERE email = ?", (user.email,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise fastapi.HTTPException(status_code=401, detail="Invalid email or password")
    
    if not bcrypt.checkpw(user.password.encode('utf-8'), row['password_hash'].encode('utf-8')):
        raise fastapi.HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_token(row['id'], row['email'])
    
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse(id=row['id'], name=row['name'], email=row['email'])
    )

@app.get("/auth/me")
async def get_current_user(authorization: str = fastapi.Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise fastapi.HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.split(" ")[1]
    payload = verify_token(token)
    
    if not payload:
        raise fastapi.HTTPException(status_code=401, detail="Invalid or expired token")
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email FROM users WHERE id = ?", (payload['user_id'],))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise fastapi.HTTPException(status_code=404, detail="User not found")
    
    return UserResponse(id=row['id'], name=row['name'], email=row['email'])

# Shop Routes
@app.get("/shops")
async def get_shops():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM shops ORDER BY rating DESC")
    shops = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {"shops": shops}

@app.get("/shops/{shop_id}")
async def get_shop(shop_id: int):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM shops WHERE id = ?", (shop_id,))
    shop = cursor.fetchone()
    
    if not shop:
        conn.close()
        raise fastapi.HTTPException(status_code=404, detail="Shop not found")
    
    cursor.execute("SELECT * FROM products WHERE shop_id = ?", (shop_id,))
    products = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    
    return {"shop": dict(shop), "products": products}

# Product Routes
@app.get("/products")
async def get_products(category: Optional[str] = None):
    conn = get_db()
    cursor = conn.cursor()
    
    if category:
        cursor.execute(
            "SELECT p.*, s.name as shop_name FROM products p JOIN shops s ON p.shop_id = s.id WHERE p.category = ?",
            (category,)
        )
    else:
        cursor.execute(
            "SELECT p.*, s.name as shop_name FROM products p JOIN shops s ON p.shop_id = s.id"
        )
    
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {"products": products}

@app.get("/products/compare")
async def compare_products(product_name: str):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute(
        """SELECT p.*, s.name as shop_name, s.address, s.phone, s.rating as shop_rating 
           FROM products p 
           JOIN shops s ON p.shop_id = s.id 
           WHERE p.name = ? 
           ORDER BY p.price ASC""",
        (product_name,)
    )
    
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return {"product_name": product_name, "comparisons": products}

@app.get("/products/categories")
async def get_product_categories():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT name FROM products ORDER BY name")
    categories = [row['name'] for row in cursor.fetchall()]
    conn.close()
    return {"categories": categories}

# Scheme Routes
@app.get("/schemes")
async def get_schemes(category: Optional[str] = None):
    conn = get_db()
    cursor = conn.cursor()
    
    if category:
        cursor.execute("SELECT * FROM schemes WHERE category = ?", (category,))
    else:
        cursor.execute("SELECT * FROM schemes")
    
    schemes = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {"schemes": schemes}

@app.get("/schemes/{scheme_id}")
async def get_scheme(scheme_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schemes WHERE id = ?", (scheme_id,))
    scheme = cursor.fetchone()
    conn.close()
    
    if not scheme:
        raise fastapi.HTTPException(status_code=404, detail="Scheme not found")
    
    return {"scheme": dict(scheme)}
