from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    r'C:\Users\Gaurav Gupta\gws-cli\credentials.json',
    ['https://www.googleapis.com/auth/gmail.readonly']
)
creds = flow.run_local_server(port=0)
print('SUCCESS:', creds.token[:20])
