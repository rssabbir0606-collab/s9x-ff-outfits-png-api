# Free Fire Profile Visitor API OB56 👁️🚀

High-performance, unbanned Free Fire profile visitor API powered by Python Flask & Async AsyncClient. Sends real-time profile visits to any Free Fire player's profile card using 100% clean guest accounts (`riadvai_`).

**Developer**: [https://t.me/TribhujBhai](https://t.me/TribhujBhai)

---

## ⚡ API Endpoints

### 1. Send Profile Visits
Sends profile visits to a target Free Fire player's profile card (`GetPlayerPersonalShow` & `GetPlayerBriefInfo`).

- **Endpoint**: `/visit`
- **Method**: `GET`
- **Parameters**:
  - `uid` (Required): Target Free Fire Player UID (e.g. `3006053690`).
  - `count` (Optional): Number of views/visits to send (Default: `10`, Max: `1000`).
  - `prefix` (Optional): Account prefix (Default: `riadvai_`).

**Example Request**:
```bash
curl "https://your-domain.com/visit?uid=3006053690&count=10"
```

**JSON Response**:
```json
{
  "status": "success",
  "developer": "https://t.me/TribhujBhai",
  "target_uid": "3006053690",
  "requested_views": 10,
  "successful_visits": 10,
  "failed_visits": 0,
  "message": "Successfully sent 10 profile visits to Free Fire UID 3006053690"
}
```

---

### 2. Generate Unbanned Visitor Accounts
Generates 100% clean, unbanned guest accounts with the prefix `riadvai_`.

- **Endpoint**: `/gen`
- **Method**: `GET`
- **Parameters**:
  - `count` (Optional): Number of accounts to generate (Default: `5`, Max: `100`).
  - `prefix` (Optional): Account name prefix (Default: `riadvai_`).

**Example Request**:
```bash
curl "https://your-domain.com/gen?count=5&prefix=riadvai_"
```

---

### 3. Server Stats
- **Endpoint**: `/stats`
- **Method**: `GET`

---

## 🛠️ Installation & Running Locally

1. Clone the repository:
   ```bash
   git clone https://github.com/memevaiya2O/ff-visitor-api.git
   cd ff-visitor-api
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the API server:
   ```bash
   python3 app.py
   ```

---

## 📜 License

MIT License. Free to use and deploy.

Developer: [https://t.me/TribhujBhai](https://t.me/TribhujBhai)
Telegram Channels: 
1️⃣ https://t.me/TechMethod
2️⃣ https://t.me/Infinity_Codex
