import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../api';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLogin: (login: string, password: string) => Promise<string | null>;
  onRegister: (data: { email: string; password: string; firstName: string; lastName: string }) => Promise<string | null>;
}

type Mode = 'login' | 'register' | 'forgot';

const inputClass = 'w-full px-3 py-2 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#81C784]';
const labelClass = 'block text-xs font-medium text-[#4A5568] mb-1';

export const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose, onLogin, onRegister }) => {
  const [mode, setMode] = useState<Mode>('login');
  const [login, setLogin] = useState('');
  const [password, setPassword] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<string[]>([]);

  // При каждом открытии — чистая форма; кнопки соцсетей показываем только если они настроены на сервере
  useEffect(() => {
    if (!isOpen) return;
    setMode('login');
    setLogin('');
    setPassword('');
    setFirstName('');
    setLastName('');
    setMessage(null);
    Promise.all(
      ['yandex', 'vk'].map((p) =>
        api.oauthUrl(p).then(() => p).catch(() => null)
      )
    ).then((list) => setProviders(list.filter((p): p is string => !!p)));
  }, [isOpen]);

  if (!isOpen) return null;

  const switchMode = (m: Mode) => {
    setMode(m);
    setMessage(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setBusy(true);
    try {
      if (mode === 'login') {
        const error = await onLogin(login.trim(), password);
        if (error) setMessage({ text: error, ok: false });
        else onClose();
      } else if (mode === 'register') {
        const error = await onRegister({ email: login.trim(), password, firstName: firstName.trim(), lastName: lastName.trim() });
        if (error) setMessage({ text: error, ok: false });
        else onClose();
      } else {
        await api.forgot(login.trim());
        setMessage({ text: 'Если такой email зарегистрирован, мы отправили на него ссылку для сброса пароля.', ok: true });
      }
    } catch (err) {
      setMessage({ text: err instanceof Error ? err.message : 'Ошибка', ok: false });
    } finally {
      setBusy(false);
    }
  };

  const handleOAuth = async (provider: string) => {
    try {
      const { url } = await api.oauthUrl(provider);
      window.location.href = url;
    } catch (err) {
      setMessage({ text: err instanceof Error ? err.message : 'Ошибка', ok: false });
    }
  };

  const titles: Record<Mode, string> = {
    login: 'Вход в аккаунт',
    register: 'Регистрация',
    forgot: 'Восстановление пароля',
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-[#CBD5E1]">
        <div className="flex items-center justify-between pb-3 border-b border-[#EDF2F7]">
          <h3 className="text-lg font-bold text-[#1A202C]">{titles[mode]}</h3>
          <button onClick={onClose} className="p-1 rounded-lg text-[#A0AEC0] hover:text-[#4A5568]" aria-label="Закрыть">
            <X className="w-5 h-5" />
          </button>
        </div>

        {mode !== 'forgot' && providers.length > 0 && (
          <div className="mt-4">
            <div className={`grid gap-2 ${providers.length === 2 ? 'grid-cols-2' : 'grid-cols-1'}`}>
              {providers.includes('vk') && (
                <button type="button" onClick={() => handleOAuth('vk')} className="py-2 rounded-xl bg-[#0077FF] hover:bg-[#0066DD] text-white text-sm font-semibold">
                  ВКонтакте
                </button>
              )}
              {providers.includes('yandex') && (
                <button type="button" onClick={() => handleOAuth('yandex')} className="py-2 rounded-xl bg-[#FC3F1D] hover:bg-[#E53515] text-white text-sm font-semibold">
                  Яндекс
                </button>
              )}
            </div>
            <div className="relative flex py-3 items-center">
              <div className="grow border-t border-gray-200"></div>
              <span className="shrink mx-3 text-xs text-gray-400">или</span>
              <div className="grow border-t border-gray-200"></div>
            </div>
          </div>
        )}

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

          <div>
            <label className={labelClass}>{mode === 'login' ? 'Email или логин' : 'Email'}</label>
            <input
              // при входе допускаем и логин (например, admin), поэтому обычный text
              type={mode === 'login' ? 'text' : 'email'}
              name="login"
              autoComplete="username"
              required
              value={login}
              onChange={(e) => setLogin(e.target.value)}
              className={inputClass}
            />
          </div>

          {mode !== 'forgot' && (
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
            {mode === 'forgot' && 'Отправить ссылку'}
          </button>
        </form>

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
              Уже есть аккаунт?{' '}
              <button type="button" onClick={() => switchMode('login')} className="text-[#2E7D32] font-semibold hover:underline">
                Войти
              </button>
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
