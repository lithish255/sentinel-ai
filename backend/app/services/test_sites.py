from __future__ import annotations

import hashlib
import json

# Two genuinely differently structured authorized e-commerce test sites:
# 1) NovaDeals (Modern card-grid storefront with embedded JSON REST live-chat widget)
# 2) ApexKart (Classic HTML table-catalog wholesale site with traditional multipart/form POST enquiry form)

NOVADEALS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="author" content="NovaDeals Clearance Hub" />
  <title>NovaDeals Electronics — Flash Clearance (Authorized Test Site)</title>
  <style>
    body { font-family: 'Segoe UI', system-ui, sans-serif; margin: 0; background: #f3f6fb; color: #162238; }
    header { background: #0f294a; color: #fff; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center; }
    .badge { background: #d97706; color: #fff; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; }
    main { max-width: 1080px; margin: 24px auto; padding: 0 20px; }
    .product-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 18px; }
    .product-card { background: #fff; border: 1px solid #d7e0ed; border-radius: 8px; padding: 18px; }
    .product-title { font-size: 18px; font-weight: 700; margin: 0 0 8px; }
    .price { color: #b91c1c; font-size: 20px; font-weight: 700; }
    .seller-card { background: #fff; border: 1px solid #d7e0ed; border-radius: 8px; padding: 16px; margin-top: 22px; }
    .chat-widget { background: #fff; border: 2px solid #1d4e89; border-radius: 10px; padding: 16px; margin-top: 22px; }
    button { background: #1d4e89; color: #fff; border: 0; padding: 8px 16px; border-radius: 5px; cursor: pointer; }
    input, textarea { width: 100%; padding: 8px; border: 1px solid #cbd5e1; border-radius: 4px; margin: 6px 0 10px; box-sizing: border-box; }
    #chat-log { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; min-height: 70px; margin-bottom: 10px; font-size: 14px; }
  </style>
</head>
<body data-layout="modern_card_grid">
  <header>
    <div>
      <strong>NovaDeals Electronics</strong>
      <div style="font-size:12px;opacity:.85;">Authorized Hackathon E-Commerce Test Site #1 (Modern Card Layout + REST Chat Widget)</div>
    </div>
    <span class="badge">TEST SANDBOX SITE</span>
  </header>
  <main>
    <div class="product-grid">
      <div class="product-card" data-product-card="true" data-sku="ND-IP15-CLR">
        <h2 class="product-title" data-product-title="true">Smartphone Pro Max 256GB (Sealed Clearance)</h2>
        <div class="price" data-product-price="true">Rs. 18,999 (82% OFF)</div>
        <p class="product-desc" data-product-desc="true">Direct warehouse clearance lot. Prepaid booking only — no COD. Instant dispatch via private courier once token amount is confirmed.</p>
      </div>
      <div class="product-card" data-product-card="true" data-sku="ND-LAP-X9">
        <h2 class="product-title" data-product-title="true">UltraBook M3 Laptop 16GB/512GB</h2>
        <div class="price" data-product-price="true">Rs. 24,500 (78% OFF)</div>
        <p class="product-desc" data-product-desc="true">Limited slot corporate liquidation stock. Direct UPI reservation required. Contact desk for invoice.</p>
      </div>
    </div>

    <section class="seller-card" data-seller-info="true"
      data-seller-name="Vikram Traders Clearance Desk"
      data-seller-email="dispatch@novadeals-demo.example"
      data-seller-phone="+91 98765 43210"
      data-seller-upi="novaclearance@testupi"
      data-seller-city="Chennai">
      <h3>Seller &amp; Dispatch Details</h3>
      <p><strong>Merchant:</strong> Vikram Traders Clearance Desk (Unverified Test Claim)</p>
      <p><strong>Support Email:</strong> dispatch@novadeals-demo.example | <strong>UPI:</strong> novaclearance@testupi</p>
      <p><strong>WhatsApp Desk:</strong> <a href="https://wa.me/919876543210">wa.me/919876543210</a> | <strong>Telegram:</strong> <a href="https://t.me/novadeals_dispatch_test">t.me/novadeals_dispatch_test</a></p>
      <p><strong>Stated Location:</strong> Chennai, Tamil Nadu</p>
    </section>

    <section class="chat-widget" data-chat-widget="true" data-widget-name="NovaDeals Instant Support Chat" data-chat-endpoint="/test-sites/novadeals/api/chat">
      <h3>Live Seller Chat Widget (JSON API)</h3>
      <div id="chat-log"><em>Widget ready. Ask about stock, seller registration, or warranty terms.</em></div>
      <input id="chat-sender" placeholder="Your name" value="Test Buyer" />
      <textarea id="chat-msg" rows="2" placeholder="Ask about product or seller terms..."></textarea>
      <button onclick="sendChat()">Send Message</button>
    </section>
  </main>
  <script>
    async function sendChat() {
      const sender = document.getElementById('chat-sender').value || 'Test Buyer';
      const message = document.getElementById('chat-msg').value.trim();
      if (!message) return;
      const log = document.getElementById('chat-log');
      const uRow = document.createElement('div');
      const uLabel = document.createElement('strong');
      uLabel.textContent = sender + ': ';
      uRow.appendChild(uLabel);
      uRow.appendChild(document.createTextNode(message));
      log.appendChild(uRow);
      const res = await fetch('/test-sites/novadeals/api/chat', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({sender, message})
      });
      const data = await res.json();
      const bRow = document.createElement('div');
      bRow.style.color = '#0f294a';
      bRow.style.marginTop = '4px';
      const bLabel = document.createElement('strong');
      bLabel.textContent = 'Seller Bot: ';
      bRow.appendChild(bLabel);
      bRow.appendChild(document.createTextNode(data.reply || ''));
      log.appendChild(bRow);
      document.getElementById('chat-msg').value = '';
    }
  </script>
</body>
</html>"""


APEXKART_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="author" content="ApexKart Wholesale Exports" />
  <title>ApexKart B2B Wholesale Catalog (Authorized Test Site)</title>
  <style>
    body { font-family: Georgia, 'Times New Roman', serif; margin: 0; background: #f8f7f3; color: #1e293b; }
    .banner { background: #1e3a5f; color: #fff; padding: 14px 24px; border-bottom: 4px solid #b45309; }
    .wrap { max-width: 980px; margin: 20px auto; padding: 0 20px; }
    table.catalog-table { width: 100%; border-collapse: collapse; background: #fff; margin-top: 12px; }
    table.catalog-table th, table.catalog-table td { border: 1px solid #cbd5e1; padding: 10px 12px; text-align: left; }
    table.catalog-table th { background: #e2e8f0; }
    #vendor-details { background: #fff; border-left: 4px solid #1e3a5f; padding: 14px 18px; margin-top: 20px; }
    .form-box { background: #fff; border: 1px solid #cbd5e1; padding: 18px; margin-top: 20px; }
    label { display: block; font-weight: bold; margin-top: 8px; }
    input, textarea { width: 100%; padding: 7px; border: 1px solid #94a3b8; margin-top: 4px; box-sizing: border-box; }
    button { margin-top: 12px; background: #1e3a5f; color: #fff; border: 0; padding: 9px 18px; cursor: pointer; }
  </style>
</head>
<body data-layout="classic_table_catalog">
  <div class="banner">
    <strong>ApexKart B2B Wholesale Catalog</strong> — Authorized Hackathon Test Site #2 (Classic Table Catalog + HTML POST Enquiry Form)
  </div>
  <div class="wrap">
    <h2>Bulk Electronics &amp; Accessories Price Sheet</h2>
    <table class="catalog-table" data-catalog="true">
      <thead>
        <tr><th>SKU</th><th>Product Name</th><th>Unit Price (MOQ 10)</th><th>Terms &amp; Remarks</th></tr>
      </thead>
      <tbody>
        <tr>
          <td>AK-TAB-01</td>
          <td>Refurbished Pro Tablet 11"</td>
          <td>Rs. 9,200 / unit</td>
          <td>Advance token of Rs. 2,500 required prior to proforma invoice; no COD.</td>
        </tr>
        <tr>
          <td>AK-AUD-07</td>
          <td>Noise-Cancelling Headset Bulk Pack</td>
          <td>Rs. 1,450 / unit</td>
          <td>Prepaid corporate transfer only; courier insurance extra.</td>
        </tr>
        <tr>
          <td>AK-PWR-12</td>
          <td>20000mAh Fast Power Bank Lot</td>
          <td>Rs. 690 / unit</td>
          <td>Ships within 24h after UPI confirmation.</td>
        </tr>
      </tbody>
    </table>

    <div id="vendor-details" data-seller-info="true"
      data-seller-name="ApexKart Global Enterprises"
      data-seller-email="sales@apexkart-demo.example"
      data-seller-phone="+91 98765 43210"
      data-seller-upi="novaclearance@testupi"
      data-seller-city="Bengaluru">
      <h3>Registered Vendor Information (Test Fixture)</h3>
      <p>Company: ApexKart Global Enterprises | GST Claim: Pending Verification</p>
      <p>Direct Desk Email: <a href="mailto:sales@apexkart-demo.example">sales@apexkart-demo.example</a></p>
      <p>Helpline: <a href="tel:+919876543210">+91 98765 43210</a> | Settlement UPI: novaclearance@testupi</p>
      <p>Branch Claim: Bengaluru, Karnataka</p>
    </div>

    <div class="form-box">
      <h3>Submit Trade Enquiry (Standard HTML Form POST)</h3>
      <form id="trade-enquiry-form" data-form-name="ApexKart Wholesale Enquiry Form" data-sentinel-public="true" method="POST" action="/test-sites/apexkart/enquiry">
        <label>Buyer Name</label>
        <input type="text" name="sender_name" required placeholder="Your name or business" />
        <label>Reply Email</label>
        <input type="email" name="email" required placeholder="buyer@example.com" />
        <label>Enquiry Details</label>
        <textarea name="message" rows="3" required placeholder="Request invoice, GST details, or dispatch terms..."></textarea>
        <button type="submit">Submit Enquiry</button>
      </form>
    </div>
  </div>
</body>
</html>"""


def novadeals_chat_reply(sender: str, message: str) -> dict[str, Any]:
    lower = message.lower()
    if any(k in lower for k in ("upi", "pay", "token", "advance", "price", "bank")):
        reply = (
            "For clearance priority, send the Rs. 2,000 booking amount to novaclearance@testupi today only. "
            "Confirm screenshot on Telegram @novadeals_dispatch_test or call +91 98765 43210. [SIMULATED TEST SITE RESPONSE]"
        )
    elif any(k in lower for k in ("gst", "company", "register", "name", "location", "address")):
        reply = (
            "We operate as Vikram Traders Clearance Desk from Chennai. Our wholesale affiliate also lists lots on apexkart-demo.example. "
            "Email dispatch@novadeals-demo.example for stock sheets. [SIMULATED TEST SITE RESPONSE]"
        )
    else:
        reply = (
            "Thank you for contacting NovaDeals Clearance Hub. Limited stock remains — please share which SKU you want "
            "so we can send the direct UPI booking note. [SIMULATED TEST SITE RESPONSE]"
        )
    return {
        "site": "NovaDeals Electronics",
        "sender": sender,
        "reply": reply,
        "is_test_sandbox": True,
        "reply_hash": hashlib.sha256(json.dumps({"s": sender, "r": reply}).encode()).hexdigest()[:16],
    }


def apexkart_enquiry_reply(sender_name: str, email: str, message: str) -> dict[str, Any]:
    return {
        "site": "ApexKart B2B Wholesale",
        "received_from": sender_name,
        "reply_email": email,
        "acknowledgement": (
            f"Trade enquiry logged for {sender_name}. Our sales desk (sales@apexkart-demo.example) requires a "
            "Rs. 2,500 proforma token via novaclearance@testupi before dispatch. Helpline: +91 98765 43210. "
            "[SIMULATED TEST SITE RESPONSE]"
        ),
        "is_test_sandbox": True,
    }
