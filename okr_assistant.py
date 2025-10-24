"""
Weekly OKR Update Assistant
Analyzes emails, call transcripts, and Slack messages to suggest OKR updates

This script:
1. Runs every Monday morning (via cron/Cloud Scheduler)
2. Fetches last week's emails, call transcripts, Slack messages
3. Uses Gemini to analyze activities against your OKRs
4. Generates suggested updates and sends them to you

Prerequisites:
pip install google-generativeai google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client slack-sdk
"""

import os
from datetime import datetime, timedelta
import google.generativeai as genai
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import pickle
import json
from slack_sdk import WebClient
from dotenv import load_dotenv  # ← THIS LINE

# Load .env file - THIS LINE TOO
load_dotenv()

# Configuration
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
GOOGLE_SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
YOUR_EMAIL = os.environ.get("YOUR_EMAIL", "your.email@redhat.com")
YOUR_SLACK_USER_ID = os.environ.get("YOUR_SLACK_USER_ID")

# Gmail API Scopes
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/gmail.send'
]

# Initialize Gemini
if not GEMINI_API_KEY:
    print("\n⚠️  ERROR: No API key found!")
    print("Please set GEMINI_API_KEY or GOOGLE_API_KEY environment variable")
    print("\nTo fix this:")
    print("  export GEMINI_API_KEY='your-key-here'")
    print("  or add it to your .env file\n")
    raise ValueError("GEMINI_API_KEY not found")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

# Your OKRs (load from file or API)
OKR_CONTEXT = """
[Example] Q3 2025 Product Launch OKRs:

1. Objective: Successfully Launch Next-Gen Product (Owner: Alex Lee)
   - KR: Complete final product testing and QA (90%)
   - KR: Secure leadership sign-off on GTM plan (100%)
   - KR: Generate 50 new MQLs in first 30 days post-launch (0%)

2. Objective: Accelerate Partner Readiness (Owner: Jamie Chen)
   - KR: Enable 10 key partners on new offering value proposition (80%)
   - KR: Finalize partner sales incentives documentation (95%)

3. Objective: Improve Content Engagement (Owner: Chris Green)
   - KR: Increase blog traffic by 15% WoW (50%)
   - KR: Create 5 new customer case studies (10%)
"""

def get_gmail_service():
    """Authenticate and return Gmail API service"""
    creds = None
    
    # Token file stores user's access and refresh tokens
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    # If no valid credentials, let user log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    return build('gmail', 'v1', credentials=creds)

def get_calendar_service():
    """Authenticate and return Calendar API service"""
    # Reuse Gmail credentials
    with open('token.pickle', 'rb') as token:
        creds = pickle.load(token)
    return build('calendar', 'v3', credentials=creds)

def get_last_week_emails(service):
    """Fetch emails from last week"""
    one_week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y/%m/%d')
    
    # Search for relevant emails
    query = f'after:{one_week_ago} (subject:channel OR subject:partner OR subject:pricing OR subject:reseller OR subject:marketplace)'
    
    try:
        results = service.users().messages().list(
            userId='me',
            q=query,
            maxResults=50
        ).execute()
        
        messages = results.get('messages', [])
        email_content = []
        
        for msg in messages[:20]:  # Limit to 20 most recent
            message = service.users().messages().get(
                userId='me',
                id=msg['id'],
                format='full'
            ).execute()
            
            # Extract subject and body
            headers = message['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            date = next((h['value'] for h in headers if h['name'] == 'Date'), '')
            
            # Get body (simplified - handle plain text only)
            parts = message['payload'].get('parts', [])
            body = ''
            if parts:
                for part in parts:
                    if part['mimeType'] == 'text/plain':
                        body = part['body'].get('data', '')
                        break
            
            email_content.append({
                'date': date,
                'subject': subject,
                'body': body[:500]  # First 500 chars
            })
        
        return email_content
    
    except Exception as e:
        print(f"Error fetching emails: {e}")
        return []

def get_last_week_calendar_events(service):
    """Fetch calendar events from last week"""
    one_week_ago = (datetime.now() - timedelta(days=7)).isoformat() + 'Z'
    now = datetime.now().isoformat() + 'Z'
    
    try:
        events_result = service.events().list(
            calendarId='primary',
            timeMin=one_week_ago,
            timeMax=now,
            maxResults=50,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        relevant_events = []
        for event in events:
            summary = event.get('summary', '')
            description = event.get('description', '')
            
            # Filter for relevant meetings
            keywords = ['channel', 'partner', 'pricing', 'reseller', 'marketplace', 'okr']
            if any(keyword in summary.lower() for keyword in keywords):
                relevant_events.append({
                    'title': summary,
                    'description': description[:300],
                    'date': event['start'].get('dateTime', event['start'].get('date'))
                })
        
        return relevant_events
    
    except Exception as e:
        print(f"Error fetching calendar events: {e}")
        return []

def get_slack_messages(channel_name='channel'):
    """Fetch Slack messages from last week in #channel"""
    try:
        client = WebClient(token=SLACK_BOT_TOKEN)
        
        # Get channel ID
        channels = client.conversations_list(types="public_channel,private_channel")
        channel_id = None
        
        for channel in channels['channels']:
            if channel['name'] == channel_name:
                channel_id = channel['id']
                break
        
        if not channel_id:
            return []
        
        # Get messages from last week
        one_week_ago = (datetime.now() - timedelta(days=7)).timestamp()
        
        result = client.conversations_history(
            channel=channel_id,
            oldest=str(one_week_ago),
            limit=100
        )
        
        messages = []
        for msg in result['messages']:
            # Only include messages from you or threads you participated in
            if msg.get('user') == YOUR_SLACK_USER_ID:
                messages.append({
                    'text': msg.get('text', ''),
                    'timestamp': msg.get('ts', '')
                })
        
        return messages
    
    except Exception as e:
        print(f"Error fetching Slack messages: {e}")
        return []

def analyze_activities_with_gemini(emails, calendar_events, slack_messages):
    """Use Gemini to analyze activities and suggest OKR updates"""
    
    # Build context
    context = f"""You are helping a Red Hat pod lead update their OKRs based on last week's activities.

Current OKRs:
{OKR_CONTEXT}

Last Week's Activities:

EMAILS ({len(emails)} total):
"""
    
    for email in emails[:10]:  # Top 10
        context += f"\n- [{email['date']}] {email['subject']}\n  {email['body'][:200]}\n"
    
    context += f"\n\nCALENDAR EVENTS ({len(calendar_events)} total):\n"
    for event in calendar_events:
        context += f"\n- {event['title']} ({event['date']})\n  {event['description'][:200]}\n"
    
    context += f"\n\nSLACK DISCUSSIONS ({len(slack_messages)} total):\n"
    for msg in slack_messages[:10]:
        context += f"\n- {msg['text'][:200]}\n"
    
    prompt = f"""{context}

Based on these activities, please suggest OKR updates for this week's Quantive update.

For each relevant OKR:
1. Suggest a new progress percentage (if applicable)
2. Provide a brief update note explaining what happened
3. Highlight any blockers or risks
4. Suggest next steps

Format your response as:

## OKR: [Name]
**Suggested Progress:** X%
**Update Note:** [Brief description of progress]
**Evidence:** [Key activities that support this update]
**Next Steps:** [What should happen next]

Focus only on OKRs where there's clear evidence of progress or activity.
Be specific and reference actual emails/meetings/discussions.
"""
    
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error analyzing with Gemini: {str(e)}"

def send_email_summary(gmail_service, suggestions):
    """Send suggested OKR updates via email"""
    from email.mime.text import MIMEText
    import base64
    
    message = MIMEText(suggestions)
    message['to'] = YOUR_EMAIL
    message['subject'] = f"🎯 Weekly OKR Update Suggestions - {datetime.now().strftime('%B %d, %Y')}"
    
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
    
    try:
        gmail_service.users().messages().send(
            userId='me',
            body={'raw': raw_message}
        ).execute()
        print("✅ OKR suggestions sent to your email!")
    except Exception as e:
        print(f"Error sending email: {e}")

def main():
    """Main function to run weekly OKR analysis"""
    print("🚀 Starting Weekly OKR Update Assistant...")
    print(f"📅 Analyzing activities from {(datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')} to today\n")
    
    # Fetch data from various sources
    print("📧 Fetching emails...")
    gmail_service = get_gmail_service()
    emails = get_last_week_emails(gmail_service)
    print(f"   Found {len(emails)} relevant emails")
    
    print("📅 Fetching calendar events...")
    calendar_service = get_calendar_service()
    calendar_events = get_last_week_calendar_events(calendar_service)
    print(f"   Found {len(calendar_events)} relevant meetings")
    
    print("💬 Fetching Slack messages...")
    slack_messages = get_slack_messages()
    print(f"   Found {len(slack_messages)} your messages in #channel")
    
    # Analyze with Gemini
    print("\n🤖 Analyzing activities with Gemini...")
    suggestions = analyze_activities_with_gemini(emails, calendar_events, slack_messages)
    
    # Print suggestions
    print("\n" + "="*60)
    print("📊 SUGGESTED OKR UPDATES")
    print("="*60)
    print(suggestions)
    print("="*60)
    
    # Send email
    print("\n📤 Sending suggestions to your email...")
    send_email_summary(gmail_service, suggestions)
    
    # Save to file for record
    output_file = f"okr_suggestions_{datetime.now().strftime('%Y%m%d')}.md"
    with open(output_file, 'w') as f:
        f.write(suggestions)
    print(f"💾 Saved suggestions to {output_file}")

if __name__ == "__main__":
    main()