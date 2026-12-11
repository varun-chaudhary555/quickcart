# Interview ki tayari (Task 5)

## 30 second intro
"Maine ek app banaya hai jisme do cheezein hain: grocery price comparison aur multi-vendor marketplace. Frontend React, backend FastAPI, database PostgreSQL. Comparison data abhi sample hai, kyunki Blinkit aur Zepto ka data bina permission ke scrape karna sahi nahi hai; isliye maine adapter design banaya hai."

## Folder samjho
| File | Kaam |
|---|---|
| `app/main.py` | App start, routers jodna, scheduler |
| `app/models.py` | Saari tables |
| `app/schemas.py` | Input validation |
| `app/auth.py` | Password hash, JWT, role check |
| `app/routers/` | APIs: compare, shop, vendor, admin, auth |
| `app/pipeline/` | Data lana, parse karna, match karna, save karna |
| `frontend/src/pages/` | Har screen ki ek file |

## Request ka safar
React `api()` -> FastAPI route -> `Depends` se login aur role check -> Pydantic validation -> SQLAlchemy query -> JSON -> React screen update.

## Sawal aur jawab

**Data kaise collect karoge?**
Pehle official ya partner API, phir licensed feed. Jahan automation allowed hai wahan Playwright page render karta hai aur BeautifulSoup HTML parse karta hai. Pagination: `next` link ya `next_page`. Rate limit: do requests ke beech gap. 429 aur 5xx par retry with backoff. 403 par ruk jaate hain.

**API response analysis kya hota hai?**
Browser DevTools ke Network tab mein dekhte hain ki page kaunsi JSON requests karta hai aur response ka structure kya hai. Use karna tabhi jab site ki terms allow karti hon.

**Cloudflare / CAPTCHA aaye to?**
Bypass nahi karenge. Yeh site ka saaf signal hai ki automated access nahi chahiye. Permission ya data partner ka raasta lenge. (PDF ke objective mein "bypass" likha hai, isliye yeh jawab confidently dena.)

**Location ka kya?**
Quick-commerce mein price aur stock pincode ke hisaab se badalte hain. Abhi project mein location nahi hai. Aage `product_prices` mein pincode column aayega.

**Product matching kaise?**
`matching.py`: naam se size nikaalo (1kg = 1000g), brand (pehla word) aur size same hona zaroori, phir common words ka score >= 0.75. Limitation: brand do words ka ho ya spelling alag ho to galti ho sakti hai; aage barcode ya manual mapping.

**Paise integer (paise) mein kyun?**
Float mein 0.1 + 0.2 != 0.3. Paise integer se hisaab exact rehta hai.

**Password kaise save hote hain?**
scrypt hash + random salt. Asli password kabhi store nahi hota.

**JWT kya hai?**
Server ka signed token jisme user id aur expiry hai. Har request mein `Authorization: Bearer` header mein jaata hai. Signature se pata chalta hai ki token badla nahi gaya.

**Role-based access?**
`require_role("admin")`. Frontend sirf button chhupata hai, asli check backend mein hai. Vendor dusre vendor ka product edit kare to 404 milta hai.

**Order splitting?**
Ek `orders` row, aur har vendor ke liye ek `vendor_orders` row. Har vendor sirf apna hissa dekhta aur update karta hai.

**Commission aur settlement?**
Commission = subtotal x 10% (`commission_bps = 1000`). Payout = subtotal - commission. Settle tabhi jab sub-order delivered ho aur payment paid ho. Dhyan rahe: COD order mein payment tab paid hoti hai jab saare bache hue sub-orders deliver ho jaayein.

**Do log ek hi aakhri item khareedein to?**
`UPDATE inventory SET quantity = quantity - n WHERE quantity >= n`. Ek hi ka update hoga, doosre ko 409.

**Transaction kyun?**
Checkout mein koi bhi item fail ho to stock aur order dono rollback.

**Price order_items mein dobara kyun?**
Vendor baad mein price badle to purana order na badle (snapshot).

**Product delete soft kyun?**
Purane orders us product ko refer karte hain.

**Comparison aur marketplace products ek table mein?**
Haan. `vendor_id` NULL matlab comparison catalogue. Simple hai; bade system mein alag tables bana sakte hain.

**SQL injection?**
SQLAlchemy parameterised queries banata hai.

**AI se banaya to tumne kya kiya?**
Sach batao: AI agent se code banaya, phir tests aur browser mein verify kiya. Do bugs mile: PostgreSQL driver mismatch aur timezone (IST time ko UTC maan liya gaya tha).

**Scale kaise karoge?**
Pagination, indexes, caching, refresh ko alag worker/cron mein, Alembic migrations.

## Demo ka order (5 minute)
1. Compare page: "milk" search, price sort, lowest highlight.
2. Customer login: do alag vendors ke items cart mein, checkout.
3. Vendor 1: status delivered tak. Vendor 2: bhi delivered.
4. Admin: Settlements -> Settle. Naya vendor register karke approve karo.
5. `/docs` aur tests dikhao.

## Submit karne se pehle khud karo
Chalao, har file ek baar padho, aur ek chhota change khud karke dekho (jaise commission 10% se 12%: `models.py` mein `commission_bps`; database dobara banana padega).
