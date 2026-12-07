import { describe, expect, it } from 'vitest';
import { getAccessToken, setAccessToken } from './session';

describe('token de sesión', () => {
  it('mantiene el token actual en memoria y permite limpiarlo', () => {
    setAccessToken('synthetic-token');
    expect(getAccessToken()).toBe('synthetic-token');
    setAccessToken(null);
    expect(getAccessToken()).toBeNull();
  });
});
