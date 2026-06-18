import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import CryptoJS from 'crypto-js';

interface AdminAuthState {
  isAuthenticated: boolean;
  adminId: string | null;
  secretKey: string | null; // Encrypted in storage
  
  // Actions
  login: (adminId: string, secretKey: string, rememberMe?: boolean) => Promise<boolean>;
  logout: () => void;
  generateSignature: (method: string, path: string, body?: any, timestamp?: string) => string;
  getAuthHeaders: (method: string, path: string, body?: any) => Record<string, string>;
}

// Simple encryption for storing secret key (not for production security, just obfuscation)
const STORAGE_KEY = 'admin_auth_v1';
const ENCRYPT_KEY = 'broker_admin_2024'; // In production, use a more secure approach

const encryptKey = (key: string): string => {
  return CryptoJS.AES.encrypt(key, ENCRYPT_KEY).toString();
};

const decryptKey = (encryptedKey: string): string => {
  const bytes = CryptoJS.AES.decrypt(encryptedKey, ENCRYPT_KEY);
  return bytes.toString(CryptoJS.enc.Utf8);
};

export const useAdminAuthStore = create<AdminAuthState>()(
  persist(
    (set, get) => ({
      isAuthenticated: false,
      adminId: null,
      secretKey: null,

      login: async (adminId: string, secretKey: string, rememberMe: boolean = false) => {
        try {
          // Test the credentials by making a request to /admin/health
          const timestamp = Math.floor(Date.now() / 1000).toString();
          const path = '/admin/health';
          const method = 'GET';
          
          // Generate HMAC signature
          const message = `${method}|${path}|${timestamp}|`;
          const signature = CryptoJS.HmacSHA256(message, secretKey).toString(CryptoJS.enc.Hex);
          
          // Make test request
          const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080'}${path}`, {
            method,
            headers: {
              'X-Admin-ID': adminId,
              'X-Admin-Timestamp': timestamp,
              'X-Admin-Signature': signature,
            },
          });

          if (response.ok) {
            // Credentials are valid
            const encryptedKey = encryptKey(secretKey);
            
            set({
              isAuthenticated: true,
              adminId,
              secretKey: encryptedKey,
            });

            // If not remember me, clear on session end
            if (!rememberMe) {
              // Store flag to clear on page close
              sessionStorage.setItem('admin_session_only', 'true');
            } else {
              sessionStorage.removeItem('admin_session_only');
            }

            return true;
          } else {
            console.error('Authentication failed:', response.status);
            return false;
          }
        } catch (error) {
          console.error('Login error:', error);
          return false;
        }
      },

      logout: () => {
        set({
          isAuthenticated: false,
          adminId: null,
          secretKey: null,
        });
        sessionStorage.removeItem('admin_session_only');
      },

      generateSignature: (method: string, path: string, body?: any, timestamp?: string) => {
        const state = get();
        if (!state.secretKey || !state.adminId) {
          throw new Error('Not authenticated');
        }

        const secretKey = decryptKey(state.secretKey);
        // Use provided timestamp or generate new one
        const ts = timestamp || Math.floor(Date.now() / 1000).toString();
        
        // Format body for signature
        let bodyStr = '';
        if (body) {
          if (typeof body === 'object') {
            // Sort keys to match backend's json.dumps(body, sort_keys=True, separators=(',', ':'))
            const sortedBody = Object.keys(body).sort().reduce((acc, key) => {
              acc[key] = body[key];
              return acc;
            }, {} as any);
            // Use compact JSON format without spaces, and escape unicode characters
            // This matches Python's json.dumps behavior with ensure_ascii=True (default)
            bodyStr = JSON.stringify(sortedBody).replace(/[\u0080-\uFFFF]/g, function(match) {
              return '\\u' + ('0000' + match.charCodeAt(0).toString(16)).slice(-4);
            });
          } else {
            bodyStr = String(body);
          }
        }

        // Create message for HMAC: METHOD|PATH|TIMESTAMP|BODY
        const message = `${method.toUpperCase()}|${path}|${ts}|${bodyStr}`;
        
        // Generate HMAC-SHA256 signature
        const signature = CryptoJS.HmacSHA256(message, secretKey).toString(CryptoJS.enc.Hex);
        
        return signature;
      },

      getAuthHeaders: (method: string, path: string, body?: any) => {
        const state = get();
        if (!state.isAuthenticated || !state.adminId || !state.secretKey) {
          throw new Error('Not authenticated');
        }

        const timestamp = Math.floor(Date.now() / 1000).toString();
        
        // Remove query parameters from path for signature generation
        // The server expects the path without query params for HMAC calculation
        const pathWithoutQuery = path.split('?')[0];
        // Pass the same timestamp to generateSignature
        const signature = state.generateSignature(method, pathWithoutQuery, body, timestamp);

        return {
          'X-Admin-ID': state.adminId,
          'X-Admin-Timestamp': timestamp,
          'X-Admin-Signature': signature,
        };
      },
    }),
    {
      name: STORAGE_KEY,
      partialize: (state) => ({
        isAuthenticated: state.isAuthenticated,
        adminId: state.adminId,
        secretKey: state.secretKey,
      }),
      onRehydrateStorage: () => (state) => {
        // Check if this was meant to be session-only
        if (sessionStorage.getItem('admin_session_only') === 'true') {
          // Clear the persisted auth
          if (state) {
            state.logout();
          }
        }
      },
    }
  )
);

// Clear auth on window close if session-only
if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', () => {
    if (sessionStorage.getItem('admin_session_only') === 'true') {
      // Clear the localStorage entry
      localStorage.removeItem(STORAGE_KEY);
    }
  });
}