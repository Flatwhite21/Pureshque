import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { api, AuthResult, PhoneCodeResult } from '../api';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLogin: (login: string, password: string) => Promise<string | null>;
  onRegister: (data: {
    email: string;
    password: string;
    passwordConfirm: string;
    firstName: string;
    lastName: string;
  }) => Promise<string | null>;
  onAuthenticated: (result: AuthResult) => Promise<void>;
}

type Mode = 'login' | 'register' | 'phone' | 'forgot';

const inputClass = 'w-full px-3 py-2 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#81C784]';
const labelClass = 'block text-xs font-medium text-[#4A5568] mb-1';

export const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose, onLogin, onRegister, onAuthenticated }) => {
  const [mode, setMode] = useState<Mode>('login');
  const [login, setLogin] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [codeSent, setCodeSent] = useState<PhoneCodeResult | null>(null);
  const [pause, setPause] = useState(0);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  // При каждом открытии — чистая форма
  useEffect(() => {
    if (!isOpen) return;
    setMode('login');
    [setLogin, setPassword, setPasswordConfirm, setFirstName, setLastName, setPhone, setCode].forEach((f) => f(''));
    setCodeSent(null);
    setMessage(null);
  }, [isOpen]);

  // Обратный отсчёт до повторной отправки кода
  useEffect(() => {
    if (pause <= 0) return;
    const t = setTimeout(() => setPause(pause - 1), 1000);
    return () => clearTimeout(t);
  }, [pause]);

  if (!isOpen) return null;

  const switchMode = (m: Mode) => {
    setMode(m);
    setMessage(null);
    setCodeSent(null);
    setCode('');
  };

  const run = async (action: () => Promise<void>) => {
    setMessage(null);
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setMessage({ text: err instanceof Error ? err.message : 'Ошибка', ok: false });
    } finally {
      setBusy(false);
    }
  };

  const sendCode = () =>
    run(async () => {
      const res = await api.phoneRequest(phone);
      setCodeSent(res);
      setPhone(res.phone);
      setPause(60);
    });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      if (mode === 'login') {
        const error = await onLogin(login.trim(), password);
        if (error) setMessage({ text: error, ok: false });
        else onClose();
      } else if (mode === 'register') {
        const error = await onRegister({ email: login.trim(), password, passwordConfirm, firstName: firstName.trim(), lastName: lastName.trim() });
        if (error) setMessage({ text: error, ok: false });
        else onClose();
      } else if (mode === 'phone') {
        if (!codeSent) {
          await sendCode();
        } else {
          const result = await api.phoneVerify(codeSent.phone, code.trim(), firstName.trim() || undefined);
          await onAuthenticated(result);
          onClose();
        }
      } else {
        await api.forgot(login.trim());
        setMessage({ text: 'Если такой email зарегистрирован, мы отправили на него ссылку для сброса пароля.', ok: true });
      }
    });
  };

  const handleOAuth = (provider: 'vk' | 'yandex') =>
    run(async () => {
      const start = await api.oauthUrl(provider);
      if (start.verifier) sessionStorage.setItem('pureshque_pkce', JSON.stringify({ verifier: start.verifier, state: start.state }));
      window.location.href = start.url;
    });

  const titles: Record<Mode, string> = {
    login: 'Вход в аккаунт',
    register: 'Регистрация',
    phone: 'Вход по номеру телефона',
    forgot: 'Восстановление пароля',
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-[#CBD5E1] max-h-[95vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-3 border-b border-[#EDF2F7]">
          <h3 className="text-lg font-bold text-[#1A202C]">{titles[mode]}</h3>
          <button onClick={onClose} className="p-1 rounded-lg text-[#A0AEC0] hover:text-[#4A5568]" aria-label="Закрыть">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 mt-4" autoComplete="on">
          {mode === 'register' && (
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Имя</label>
                <input type="text" required value={firstName} onChange={(e) => setFirstName(e.target.value)} className={inputClass} />
              </div>
              <div>
                <label className={labelClass}>Фамилия</label>
                <input type="text" value={lastName} onChange={(e) => setLastName(e.target.value)} className={inputClass} />
              </div>
            </div>
          )}

          {mode !== 'phone' && (
            <div>
              <label className={labelClass}>{mode === 'login' ? 'Email или телефон' : 'Email'}</label>
              <input
                type={mode === 'login' ? 'text' : 'email'}
                name="login"
                autoComplete="username"
                required
                value={login}
                onChange={(e) => setLogin(e.target.value)}
                className={inputClass}
              />
            </div>
          )}

          {(mode === 'login' || mode === 'register') && (
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-medium text-[#4A5568]">Пароль</label>
                {mode === 'login' && (
                  <button type="button" onClick={() => switchMode('forgot')} className="text-xs text-[#2E7D32] hover:underline">
                    Забыли пароль?
                  </button>
                )}
              </div>
              <input
                type="password"
                name="password"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                required
                minLength={mode === 'register' ? 6 : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={inputClass}
              />
              {mode === 'register' && <p className="text-xs text-[#718096] mt-1">Не короче 6 символов</p>}
            </div>
          )}

          {mode === 'register' && (
            <div>
              <label className={labelClass}>Повторите пароль</label>
              <input
                type="password"
                autoComplete="new-password"
                required
                value={passwordConfirm}
                onChange={(e) => setPasswordConfirm(e.target.value)}
                className={`${inputClass} ${passwordConfirm && passwordConfirm !== password ? 'border-red-400' : ''}`}
              />
              {passwordConfirm && passwordConfirm !== password && <p className="text-xs text-red-600 mt-1">Пароли не совпадают</p>}
            </div>
          )}

          {mode === 'phone' && (
            <>
              <div>
                <label className={labelClass}>Номер телефона</label>
                <input
                  type="tel"
                  autoComplete="tel"
                  required
                  disabled={!!codeSent}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className={`${inputClass} disabled:bg-[#F7FAFC]`}
                />
              </div>
              {codeSent && (
                <div>
                  <label className={labelClass}>Код из SMS</label>
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    required
                    autoFocus
                    value={code}
                    onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                    className={`${inputClass} tracking-[0.4em] text-center text-lg font-semibold`}
                  />
                  {codeSent.debugCode && (
                    <p className="mt-1.5 text-xs text-amber-800 bg-amber-50 rounded-lg p-2">
                      SMS-сервис не подключён (режим разработки). Ваш код: <b>{codeSent.debugCode}</b>
                    </p>
                  )}
                  <div className="flex items-center justify-between mt-1.5 text-xs">
                    <button type="button" onClick={() => switchMode('phone')} className="text-[#718096] hover:underline">
                      Изменить номер
                    </button>
                    <button
                      type="button"
                      disabled={pause > 0 || busy}
                      onClick={sendCode}
                      className="text-[#2E7D32] hover:underline disabled:text-[#A0AEC0] disabled:no-underline"
                    >
                      {pause > 0 ? `Отправить снова через ${pause} с` : 'Отправить код снова'}
                    </button>
                  </div>
                </div>
              )}
              {codeSent && (
                <div>
                  <label className={labelClass}>Как вас зовут (если вы здесь впервые)</label>
                  <input type="text" value={firstName} onChange={(e) => setFirstName(e.target.value)} className={inputClass} />
                </div>
              )}
            </>
          )}

          {message && (
            <div className={`p-2.5 rounded-xl text-xs font-medium ${message.ok ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-700'}`}>
              {message.text}
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-xl bg-[#4CAF50] hover:bg-[#43A047] disabled:opacity-60 text-white text-sm font-bold transition-colors"
          >
            {mode === 'login' && 'Войти'}
            {mode === 'register' && 'Зарегистрироваться'}
            {mode === 'phone' && (codeSent ? 'Подтвердить и войти' : 'Получить код')}
            {mode === 'forgot' && 'Отправить ссылку'}
          </button>
        </form>

        {(mode === 'login' || mode === 'register') && (
          <div className="mt-4">
            <div className="relative flex pb-3 items-center">
              <div className="grow border-t border-gray-200"></div>
              <span className="shrink mx-3 text-xs text-gray-400">или войти через</span>
              <div className="grow border-t border-gray-200"></div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <button type="button" disabled={busy} onClick={() => handleOAuth('vk')} className="py-2 rounded-xl bg-[#0077FF] hover:bg-[#0066DD] text-white text-xs font-semibold whitespace-nowrap">
                VK ID
              </button>
              <button type="button" disabled={busy} onClick={() => handleOAuth('yandex')} className="py-2 rounded-xl bg-[#FC3F1D] hover:bg-[#E53515] text-white text-xs font-semibold whitespace-nowrap">
                Яндекс ID
              </button>
              <button type="button" disabled={busy} onClick={() => switchMode('phone')} className="py-2 rounded-xl border border-[#CBD5E1] hover:bg-[#F1F5F9] text-[#2D3748] text-xs font-semibold whitespace-nowrap">
                Телефон
              </button>
            </div>
          </div>
        )}

        <div className="mt-4 pt-3 border-t border-[#EDF2F7] text-center text-xs text-[#718096]">
          {mode === 'login' ? (
            <span>
              Нет аккаунта?{' '}
              <button type="button" onClick={() => switchMode('register')} className="text-[#2E7D32] font-semibold hover:underline">
                Зарегистрироваться
              </button>
            </span>
          ) : (
            <span>
              {mode === 'register' ? 'Уже есть аккаунт? ' : ''}
              <button type="button" onClick={() => switchMode('login')} className="text-[#2E7D32] font-semibold hover:underline">
                {mode === 'register' ? 'Войти' : 'Войти по email и паролю'}
              </button>
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
