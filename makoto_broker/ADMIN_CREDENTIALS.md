# Admin Credentials for Monitor Dashboard

## ⚠️ IMPORTANT: Keep these credentials secure!

### Admin User 1 - JieYe
- **Admin ID**: `JieYe`
- **Secret Key**: `<set in /broker/FastAPI/.env, do not commit>`

### Admin User 2 - Admin2
- **Admin ID**: `Admin2`
- **Secret Key**: `<set in /broker/FastAPI/.env, do not commit>`

## How to Login

1. Navigate to the monitoring dashboard: `http://localhost:5173/login`
2. Enter your Admin ID (e.g., "JieYe")
3. Enter your Secret Key (the long hex string above)
4. Click "Sign in"

## Security Notes

- These keys are stored in `/broker/FastAPI/.env`
- All admin access is logged in `admin_audit.log`
- Failed login attempts are tracked and alerted
- Keys should be rotated regularly (recommended: every 30 days)

## Testing the Authentication

You can test the authentication using curl:

```bash
# Generate timestamp
TIMESTAMP=$(date +%s)

# Admin ID
ADMIN_ID="JieYe"

# Secret Key
SECRET="<your-admin-secret-key>"

# Generate HMAC signature (requires openssl)
MESSAGE="GET|/admin/health|$TIMESTAMP|"
SIGNATURE=$(echo -n "$MESSAGE" | openssl dgst -sha256 -hmac "$SECRET" -hex | cut -d' ' -f2)

# Make request
curl -H "X-Admin-ID: $ADMIN_ID" \
     -H "X-Admin-Timestamp: $TIMESTAMP" \
     -H "X-Admin-Signature: $SIGNATURE" \
     http://localhost:8080/admin/health
```

## TODO (Future Enhancements)

1. **IP Whitelist Verification**
   - Will restrict access to specific IP addresses
   - Configuration: `ADMIN_ALLOWED_IPS` in `.env`

2. **Dynamic OTP/2FA**
   - Will add time-based one-time passwords
   - Each admin will have their own TOTP secret
   - Configuration: `ADMIN_OTP_ENABLED` in `.env`