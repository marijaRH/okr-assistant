# OKR Update Assistant 🎯

Automatically generate weekly OKR update suggestions by analyzing your emails, calendar events, and Slack messages using Google Gemini AI.

## 🚀 What This Does

Every Monday (or on-demand), this tool:
1. **Scans your Gmail** for emails about channels, partners, pricing
2. **Reviews your Calendar** for relevant meetings  
3. **Checks Slack** for your messages (optional)
4. **Analyzes with Gemini AI** to understand progress
5. **Generates OKR update suggestions** with evidence
6. **Emails you the results** ready for Quantive

### Example Output
```markdown
## OKR: Cloud Reseller Program
**Suggested Progress:** 90% (up from 85%)
**Update Note:** Closed Partner X deal, enabled PES team on pricing
**Evidence:**
- Email: "Partner X - Private Offer" (Oct 8)
- Meeting: "PES Sync" (Oct 9)
**Next Steps:** Replicate with Partner Y
```

## 📋 Prerequisites

- Python 3.8 or higher
- Google account (Gmail)
- Gemini API key (free)

## 🔧 Installation

### 1. Clone the Repository
```bash
git clone https://github.com/YOUR_USERNAME/okr-assistant.git
cd okr-assistant
```

### 2. Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Get Gemini API Key

1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Click "Create API Key"
3. Copy the key (starts with `AIza...`)

### 5. Set Up Google OAuth

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project: "OKR Assistant"
3. Enable APIs: Gmail API + Google Calendar API
4. Create OAuth credentials:
   - Type: "Desktop app"
   - Download JSON
   - Save as `credentials.json` in project folder

### 6. Configure Environment

Create `.env` file:
```bash
cp .env.example .env
nano .env  # or use any text editor
```

Add your values:
### 7. Customize Your OKRs

Edit `okr_assistant.py` and update the `OKR_CONTEXT` variable:
```python
OKR_CONTEXT = """
Your Pod - Q3 2025 OKRs:

1. Objective Name
   - KR: Key Result 1 (Current: X%)
   - KR: Key Result 2 (Current: Y%)
"""
```

## ▶️ Usage

### Run Once
```bash
python3 okr_assistant.py
```

**First time:** Browser will open for Google authentication. Grant permissions.

### Automate Weekly (Cron)
```bash
crontab -e

# Add this line (runs every Monday at 8 AM):
0 8 * * 1 cd /path/to/okr-assistant && /path/to/venv/bin/python okr_assistant.py
```

## 🎨 Customization

### Change Email Search Keywords

In `okr_assistant.py`, line ~115:
```python
query = f'after:{one_week_ago} (subject:YOUR_KEYWORDS OR from:specific@email.com)'
```

### Adjust Time Range
```python
# Look back 14 days instead of 7
one_week_ago = (datetime.now() - timedelta(days=14))
```

### Change AI Model
```python
model = genai.GenerativeModel('gemini-1.5-pro')  # More capable
# or
model = genai.GenerativeModel('gemini-2.5-flash')  # Faster, cheaper
```

## 🐛 Troubleshooting

### "No module named 'dotenv'"
```bash
pip install python-dotenv
```

### "GEMINI_API_KEY not found"
- Check `.env` file exists
- Verify no extra spaces: `GEMINI_API_KEY=your-key` (not `= your-key`)
- Try: `cat .env` to see contents

### "No emails found"
- Check search keywords match your emails
- Try broader terms
- Verify emails exist in date range

### Browser doesn't open for auth
- Copy URL from terminal and paste in browser
- Complete authentication manually

## 🔒 Security

**Never commit these files:**
- `.env` (your API keys)
- `credentials.json` (OAuth secrets)
- `token.pickle` (auth token)

Already protected by `.gitignore` ✅

## 📄 License

MIT License - See [LICENSE](LICENSE) file

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Commit changes: `git commit -m 'Add feature'`
4. Push: `git push origin feature-name`
5. Open Pull Request

## 🆘 Support

- **Issues:** [Open an issue](https://github.com/YOUR_USERNAME/okr-assistant/issues)
- **Email:** your.email@redhat.com
- **Slack:** #channel

## 🎉 Acknowledgments

Built for Red Hat RHEL Route Acceleration Pod to make OKR updates less painful!

---

**Made with ❤️ using Google Gemini AI**
