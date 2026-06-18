# Container Integration Guide

This document explains how the frontend integrates with the Makoto container environment, particularly regarding user ID management.

## User ID Flow

The Makoto system uses a consistent user ID across all components to maintain conversation context and user sessions.

### 1. Container Environment

When running in a container (Docker), the user ID is set as an environment variable:
```bash
MY_USER_ID=your_unique_user_id
```

### 2. Frontend Access

The container startup script (`scripts/start_local_stack.py`) transforms this to a Vite-compatible variable:
```python
# Backend uses MY_USER_ID
# Frontend needs VITE_ prefix
VITE_MY_USER_ID = MY_USER_ID
```

### 3. Priority Order

The frontend checks for user ID in this order:

1. **Container-provided ID** via `VITE_MY_USER_ID` environment variable
2. **Stored ID** in localStorage (for consistency across sessions)
3. **Generated ID** if none exists (for standalone development)

## Running with Container

### Option 1: Using the Start Script
```bash
# Set your user ID
export MY_USER_ID=your_user_id

# Run the local stack
python scripts/start_local_stack.py
```

### Option 2: Direct Environment Variable
```bash
# Set the Vite variable directly
VITE_MY_USER_ID=your_user_id npm run dev
```

### Option 3: Docker Compose
Add to your `.env` file:
```
MY_USER_ID=your_user_id
VITE_MY_USER_ID=your_user_id
```

## Development vs Production

- **Development**: User ID is auto-generated and stored in localStorage
- **Container/Production**: User ID is provided by the container environment
- **Debugging**: Check console logs for "[Makoto] Using container user ID:" messages

## Verification

To verify the correct user ID is being used:

1. Open browser developer console
2. Look for log messages starting with `[Makoto]`
3. Check the Network tab for `/chat/stream` requests - the `user_id` parameter should match

## Troubleshooting

If the frontend is not using the container user ID:

1. Ensure `VITE_MY_USER_ID` is set in the environment
2. Restart the Vite dev server after setting environment variables
3. Clear localStorage if you want to force using the container ID
4. Check that the `.env` file is being loaded correctly