import React, { useState } from 'react';

export default function AuthPage({ apiBase, onLogin }) {
  const [isSignup, setSignup] = useState(false);
  const [form, setForm] = useState({ name: '', email: '', password: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const update = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const response = await fetch(`${apiBase}/auth/${isSignup ? 'signup' : 'login'}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your details.');
      }
      onLogin(data);
    } catch (err) {
      setError(err instanceof TypeError ? 'Cannot reach the server. Is the backend running?' : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <div className="auth-card">
        <img src={import.meta.env.BASE_URL + (isSignup ? 'bacteria-cocci.svg' : 'bacteria-bacilli.svg')} alt="" />
        <form onSubmit={submit}>
          <h1>{isSignup ? 'Create an account' : 'Welcome back'}</h1>
          {isSignup && (
            <label>Full name
              <input required maxLength={80} autoComplete="name" value={form.name} onChange={update('name')} />
            </label>
          )}
          <label>Email
            <input type="email" required autoComplete="email" value={form.email} onChange={update('email')} />
          </label>
          <label>Password
            <input type="password" required minLength={8} maxLength={128}
              autoComplete={isSignup ? 'new-password' : 'current-password'}
              value={form.password} onChange={update('password')} />
          </label>
          {error && <div className="error" role="alert">{error}</div>}
          <button className="primary" disabled={busy}>
            {busy ? 'Please wait...' : isSignup ? 'Sign up' : 'Log in'}
          </button>
          <button type="button" className="link-button" onClick={() => { setSignup(!isSignup); setError(''); }}>
            {isSignup ? 'Already have an account? Log in' : 'New here? Create an account'}
          </button>
        </form>
      </div>
    </main>
  );
}
