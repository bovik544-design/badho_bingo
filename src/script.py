import os
from flask import Flask, render_template_string, request, jsonify, redirect, session

app = Flask(__name__)
app.secret_key = "super_secret_raffle_key_9988"  # Needed for password session login

# ==========================================
# CONFIGURATION & GLOBAL DATA
# ==========================================
ADMIN_PASSWORD = "6767"
TOTAL_TICKETS = 100

# In-memory database structure: { ticket_number: {"status": "Available", "name": "", "screenshot": None} }
# This allows instant updates across all global users instantly when they refresh.
if not hasattr(app, 'tickets_db'):
    app.tickets_db = {i: {"status": "Available", "name": "", "screenshot": None} for i in range(1, TOTAL_TICKETS + 1)}

# ==========================================
# UI TEMPLATES (HTML/CSS)
# ==========================================

SHARED_CSS = """
<style>
    body { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background-color: #f4f6f9; margin: 0; padding: 20px; text-align: center; color: #333; }
    h1 { color: #1e293b; margin-bottom: 5px; font-size: 28px; }
    p { color: #64748b; font-size: 15px; margin-top: 0; }
    .legend { display: flex; justify-content: center; gap: 20px; margin: 20px auto; background: white; padding: 10px; border-radius: 8px; max-width: 500px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
    .legend-item { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500; }
    .box-sample { width: 16px; height: 16px; border-radius: 4px; }
    
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(80px, 1fr)); gap: 12px; max-width: 650px; margin: 20px auto; padding: 10px; }
    .ticket { padding: 18px 5px; border-radius: 10px; font-weight: bold; color: white; transition: all 0.2s ease; font-size: 13px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; box-shadow: 0 2px 4px rgba(0,0,0,0.04); }
    
    .Available { background-color: #10b981; cursor: pointer; }
    .Available:hover { transform: translateY(-2px); box-shadow: 0 4px 8px rgba(16, 185, 129, 0.2); }
    .Pending { background-color: #f59e0b; color: white; cursor: not-allowed; }
    .Occupied { background-color: #ef4444; color: white; cursor: not-allowed; }
    
    .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(15, 23, 42, 0.6); backdrop-filter: blur(4px); justify-content: center; align-items: center; padding: 20px; box-sizing: border-box; z-index: 100; }
    .modal-content { background: white; padding: 30px; border-radius: 16px; max-width: 420px; width: 100%; text-align: left; box-shadow: 0 20px 25px -5px rgba(0,0,0,0.1); }
    .modal h3 { margin-top: 0; color: #1e293b; font-size: 20px; }
    label { display: block; margin: 16px 0 6px; font-weight: 600; color: #475569; font-size: 14px; }
    input[type="text"], input[type="password"], input[type="file"] { width: 100%; padding: 12px; border: 1px solid #cbd5e1; border-radius: 8px; box-sizing: border-box; font-size: 15px; background-color: #f8fafc; }
    input:focus { outline: none; border-color: #3b82f6; background-color: white; }
    
    .btn-submit { background-color: #10b981; color: white; border: none; padding: 14px; width: 100%; border-radius: 8px; font-weight: bold; cursor: pointer; margin-top: 20px; font-size: 16px; transition: background 0.2s; }
    .btn-submit:hover { background-color: #059669; }
    .btn-close { background-color: #e2e8f0; color: #475569; border: none; padding: 10px; width: 100%; border-radius: 8px; font-weight: 600; cursor: pointer; margin-top: 8px; font-size: 14px; }
    
    .admin-container { max-width: 600px; margin: 0 auto; padding: 10px; }
    .admin-card { background: white; padding: 20px; margin: 15px 0; border-radius: 12px; border-left: 6px solid #f59e0b; text-align: left; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); }
    .btn-approve { background-color: #10b981; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: bold; cursor: pointer; margin-right: 10px; font-size: 14px; }
    .btn-reject { background-color: #ef4444; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: bold; cursor: pointer; font-size: 14px; }
    .receipt-preview { width: 100%; max-height: 250px; object-fit: contain; background: #f8fafc; margin: 12px 0; border-radius: 8px; border: 1px dashed #cbd5e1; cursor: pointer; }
    
    .login-box { background: white; padding: 35px; border-radius: 16px; max-width: 360px; margin: 100px auto; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.05); border: 1px solid #e2e8f0; text-align: left; }
</style>
"""

USER_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bingo Raffle Pool</title>
    """ + SHARED_CSS + """
</head>
<body>
    <h1>🎰 Bingo Raffle Pool</h1>
    <p>Tap any available green square to secure your number spot!</p>
    
    <div class="legend">
        <div class="legend-item"><div class="box-sample Available"></div> Available</div>
        <div class="legend-item"><div class="box-sample Pending"></div> Pending Admin</div>
        <div class="legend-item"><div class="box-sample Occupied"></div> Taken / Closed</div>
    </div>
    
    <div class="grid">
        {% for num, data in db.items() %}
            <div class="ticket {{ data.status }}" onclick="openBooking('{{ num }}', '{{ data.status }}')">
                {% if data.status == 'Occupied' %}
                    {{ data.name }}
                {% else %}
                    {{ num }}
                {% endif %}
            </div>
        {% endfor %}
    </div>

    <div id="bookingModal" class="modal">
        <div class="modal-content">
            <h3>Book Number #<span id="selectedNumText"></span></h3>
            <form id="raffleForm">
                <input type="hidden" id="ticketNumber" name="ticket_number">
                
                <label>Your Name:</label>
                <input type="text" id="userName" name="username" placeholder="Enter your display name" required>
                
                <label>Payment Screenshot (Receipt):</label>
                <input type="file" id="screenshot" accept="image/*" required>
                
                <button type="submit" class="btn-submit">Submit Request</button>
                <button type="button" class="btn-close" onclick="closeModal()">Cancel</button>
            </form>
        </div>
    </div>

    <script>
        function openBooking(num, status) {
            if (status !== 'Available') return;
            document.getElementById('ticketNumber').value = num;
            document.getElementById('selectedNumText').innerText = num;
            document.getElementById('bookingModal').style.display = 'flex';
        }
        function closeModal() { document.getElementById('bookingModal').style.display = 'none'; }
        
        document.getElementById('raffleForm').onsubmit = async (e) => {
            e.preventDefault();
            
            let num = document.getElementById('ticketNumber').value;
            let name = document.getElementById('userName').value;
            let fileInput = document.getElementById('screenshot').files[0];
            
            // Convert uploaded image to Base64 data-string format for instant, zero-drive cross-device syncing
            let reader = new FileReader();
            reader.readAsDataURL(fileInput);
            reader.onload = async function () {
                let base64Image = reader.result;
                
                let payload = { ticket_number: num, username: name, image_data: base64Image };
                
                let response = await fetch('/book', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                
                let result = await response.json();
                if (result.success) {
                    alert('🎉 Your request has been sent! Refresh the page to see updates.');
                    location.reload();
                } else {
                    alert('❌ Error: ' + result.message);
                }
            };
        };
    </script>
</body>
</html>
"""

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Admin Login</title>
    """ + SHARED_CSS + """
</head>
<body>
    <div class="login-box">
        <h2 style="margin-top:0; color:#1e293b;">🛡️ Dashboard Login</h2>
        <p>Enter your secret passcode to access your uncle's admin dashboard.</p>
        <form method="POST" action="/admin/login">
            <label>Passcode:</label>
            <input type="password" name="password" placeholder="••••" required>
            {% if error %}
                <p style="color:#ef4444; font-size:13px; margin-top:8px; font-weight:600;">❌ Incorrect passcode. Try again.</p>
            {% endif %}
            <button type="submit" class="btn-submit" style="background-color:#3b82f6;">Unlock Dashboard</button>
        </form>
    </div>
</body>
</html>
"""

ADMIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Admin Control Panel</title>
    """ + SHARED_CSS + """
</head>
<body>
    <div class="admin-container">
        <h1>🛡️ Admin Dashboard</h1>
        <p style="margin-bottom:20px;"><a href="/" style="color:#3b82f6; text-decoration:none; font-weight:600;">← View Public Live Board</a> | <a href="/admin/logout" style="color:#ef4444; text-decoration:none; font-weight:600; margin-left:10px;">Logout</a></p>
        <hr style="border:0; border-top:1px solid #e2e8f0;">
        
        <h2 style="text-align:left; color:#1e293b; font-size:20px; margin-top:20px;">⏳ Pending Requests</h2>
        
        {% set count = namespace(value=0) %}
        {% for num, data in db.items() %}
            {% if data.status == 'Pending' %}
                {% set count.value = count.value + 1 %}
                <div class="admin-card">
                    <h3 style="margin-top:0; color:#1e293b;">Number Selection: #{{ num }}</h3>
                    <p style="margin-bottom:8px;"><strong>Customer Name:</strong> {{ data.name }}</p>
                    <p style="margin:0;"><strong>Receipt Image:</strong></p>
                    <img src="{{ data.screenshot }}" class="receipt-preview" onclick="window.open(this.src)">
                    <div style="margin-top:15px;">
                        <button class="btn-approve" onclick="processDecision('approve', '{{ num }}')">✅ Approve Spot</button>
                        <button class="btn-reject" onclick="processDecision('reject', '{{ num }}')">❌ Reject & Clear</button>
                    </div>
                </div>
            {% endif %}
        {% endfor %}
        
        {% if count.value == 0 %}
            <p style="text-align:left; color:#94a3b8; font-style:italic; background:white; padding:20px; border-radius:12px; border:1px dashed #cbd5e1;">No users are waiting for confirmation right now.</p>
        {% endif %}
    </div>

    <script>
        async function processDecision(action, num) {
            let response = await fetch('/admin/decision', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ action: action, ticket_number: num })
            });
            let result = await response.json();
            if (result.success) { location.reload(); }
        }
    </script>
</body>
</html>
"""

# ==========================================
# CONTROLLERS & CONTROLLER ENDPOINTS
# ==========================================

@app.route('/')
def home():
    return render_template_string(USER_HTML, db=app.tickets_db)

@app.route('/admin')
def admin_page():
    if session.get('is_admin'):
        return render_template_string(ADMIN_HTML, db=app.tickets_db)
    return render_template_string(LOGIN_HTML, error=False)

@app.route('/admin/login', methods=['POST'])
def admin_login():
    entered_password = request.form.get('password')
    if entered_password == ADMIN_PASSWORD:
        session['is_admin'] = True
        return redirect('/admin')
    return render_template_string(LOGIN_HTML, error=True)

@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return redirect('/admin')

@app.route('/book', methods=['POST'])
def book_ticket():
    data = request.get_json()
    ticket_num = int(data.get('ticket_number'))
    username = data.get('username')
    image_base64 = data.get('image_data')
    
    if ticket_num not in app.tickets_db:
        return jsonify({"success": False, "message": "Invalid number sequence selection."})
        
    if app.tickets_db[ticket_num]["status"] != "Available":
        return jsonify({"success": False, "message": "This number was already clicked by someone else!"})
        
    # Saves parameters straight to central variable memory loop instantly
    app.tickets_db[ticket_num] = {
        "status": "Pending",
        "name": username,
        "screenshot": image_base64
    }
    return jsonify({"success": True})

@app.route('/admin/decision', methods=['POST'])
def admin_decision():
    if not session.get('is_admin'):
        return jsonify({"success": False, "message": "Unauthorized entry lock."}), 403
        
    data = request.get_json()
    action = data.get('action')
    ticket_num = int(data.get('ticket_number'))
    
    if ticket_num in app.tickets_db:
        if action == 'approve':
            app.tickets_db[ticket_num]["status"] = "Occupied"
        elif action == 'reject':
            app.tickets_db[ticket_num] = {"status": "Available", "name": "", "screenshot": None}
            
    return jsonify({"success": True})

if __name__ == '__main__':
    # Configured to scale and bind inside external multi-user cloud web setups
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
