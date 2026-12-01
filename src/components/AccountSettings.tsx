import React, { useRef, useState } from 'react';
import { api, PhoneCodeResult, setToken } from '../api';
import { User } from '../types';

interface Props {
  user: User;
  onUserChange: (user: User) => void;
}

type Note = { text: string; ok: boolean } | null;

const card = 'bg-white rounded-2xl p-6 sm:p-8 border border-[#E0E7DE] shadow-xs';
const input = 'w-full px-3 py-2 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#81C784]';
const label = 'block text-xs font-medium text-[#4A5568] mb-1';
const primaryBtn = 'px-4 py-2 rounded-xl bg-[#4CAF50] hover:bg-[#43A047] disabled:opacity-60 text-white text-sm font-bold';
const ghostBtn = 'px-3 py-2 rounded-xl border border-[#CBD5E1] hover:bg-[#F1F5F9] text-xs font-semibold text-[#4A5568]';

const Message: React.FC<{ note: Note }> = ({ note }) =>
  note ? (
    <p className={`mt-3 p-2.5 rounded-xl text-xs font-medium ${note.ok ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-700'}`}>
      {note.text}
    </p>
  ) : null;

const errText = (e: unknown) => (e instanceof Error ? e.message : 'Ошибка');

export const AccountSettings: React.FC<Props> = ({ user, onUserChange }) => {
  // --- личные данные
  const [firstName, setFirstName] = useState(user.firstName);
  const [lastName, setLastName] = useState(user.lastName);
  const [email, setEmail] = useState(user.email);
  const [dataNote, setDataNote] = useState<Note>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  // --- телефон
  const [changingPhone, setChangingPhone] = useState(false);
  const [phone, setPhone] = useState('');
  const [codeInfo, setCodeInfo] = useState<PhoneCodeResult | null>(null);
  const [code, setCode] = useState('');
  const [phoneNote, setPhoneNote] = useState<Note>(null);

  // --- пароль
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passNote, setPassNote] = useState<Note>(null);

  const [busy, setBusy] = useState(false);
  const guard = async (note: (n: Note) => void, fn: () => Promise<void>) => {
    setBusy(true);
    note(null);
    try {
      await fn();
    } catch (e) {
      note({ text: errText(e), ok: false });
    } finally {
      setBusy(false);
    }
  };

  const saveData = (e: React.FormEvent) => {
    e.preventDefault();
    guard(setDataNote, async () => {
      const updated = await api.updateAccount({ firstName, lastName, email });
      onUserChange(updated);
      setEmail(updated.email);
      setDataNote({
        text: updated.email !== user.email ? 'Данные сохранены. Мы отправили письмо для подтверждения нового email.' : 'Данные сохранены.',
        ok: true,
      });
    });
  };

  const changeAvatar = (file: File | null) =>
    guard(setDataNote, async () => {
      onUserChange(file ? await api.uploadAvatar(file) : await api.removeAvatar());
    });

  const resendEmail = () =>
    guard(setDataNote, async () => {
      await api.resendConfirmation();
      setDataNote({ text: 'Письмо отправлено. Проверьте почту (в учебном режиме ссылка печатается в консоли backend).', ok: true });
    });

  const requestCode = () =>
    guard(setPhoneNote, async () => {
      const res = await api.accountPhoneRequest(phone);
      setCodeInfo(res);
      setPhone(res.phone);
    });

  const confirmCode = (e: React.FormEvent) => {
    e.preventDefault();
    guard(setPhoneNote, async () => {
      onUserChange(await api.accountPhoneConfirm(codeInfo!.phone, code));
      setChangingPhone(false);
      setCodeInfo(null);
      setCode('');
      setPhone('');
      setPhoneNote({ text: 'Номер телефона подтверждён.', ok: true });
    });
  };

  const detachPhone = () =>
    guard(setPhoneNote, async () => {
      onUserChange(await api.removePhone());
      setPhoneNote({ text: 'Номер отвязан.', ok: true });
    });

  const savePassword = (e: React.FormEvent) => {
    e.preventDefault();
    guard(setPassNote, async () => {
      const res = await api.changePassword({ oldPassword, newPassword, confirmPassword });
      setToken(res.access);
      onUserChange(res.user);
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setPassNote({ text: 'Пароль изменён.', ok: true });
    });
  };

  const showPhoneForm = !user.phone || changingPhone;
  const mismatch = confirmPassword !== '' && confirmPassword !== newPassword;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
      {/* Личные данные */}
      <form onSubmit={saveData} className={card}>
        <h2 className="text-xl font-bold text-[#1A202C] pb-3 mb-5 border-b border-[#EDF2F7]">Личные данные</h2>

        <div className="flex items-center gap-4 mb-5">
          {user.avatarUrl ? (
            <img src={user.avatarUrl} alt="" className="w-16 h-16 rounded-full object-cover ring-2 ring-[#81C784]" />
          ) : (
            <div className="w-16 h-16 rounded-full bg-[#E8F5E9] text-[#1B5E20] flex items-center justify-center font-bold text-2xl">
              {(user.firstName || '?')[0]}
            </div>
          )}
          <div className="flex gap-2">
            <input ref={fileInput} type="file" accept="image/*" className="hidden"
              onChange={(e) => { const f = e.target.files?.[0]; if (f) changeAvatar(f); e.target.value = ''; }} />
            <button type="button" onClick={() => fileInput.current?.click()} className={ghostBtn}>
              {user.avatarUrl ? 'Заменить фото' : 'Загрузить фото'}
            </button>
            {user.avatarUrl && (
              <button type="button" onClick={() => changeAvatar(null)} className="px-3 py-2 rounded-xl bg-red-50 text-red-600 hover:bg-red-100 text-xs font-semibold">
                Удалить
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={label}>Имя</label>
            <input required value={firstName} onChange={(e) => setFirstName(e.target.value)} className={input} />
          </div>
          <div>
            <label className={label}>Фамилия</label>
            <input value={lastName} onChange={(e) => setLastName(e.target.value)} className={input} />
          </div>
        </div>

        <div className="mt-3">
          <label className={label}>Email</label>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className={input} />
          {user.email && (
            <p className="mt-1.5 text-xs">
              {user.emailVerified ? (
                <span className="text-green-700">✓ Email подтверждён</span>
              ) : (
                <span className="text-amber-700">
                  Email не подтверждён.{' '}
                  <button type="button" onClick={resendEmail} className="underline hover:no-underline">Отправить письмо ещё раз</button>
                </span>
              )}
            </p>
          )}
        </div>

        <button type="submit" disabled={busy} className={`${primaryBtn} mt-5`}>Сохранить</button>
        <Message note={dataNote} />
      </form>

      <div className="space-y-8">
        {/* Телефон */}
        <div className={card}>
          <h2 className="text-xl font-bold text-[#1A202C] pb-3 mb-4 border-b border-[#EDF2F7]">Телефон</h2>

          {!showPhoneForm ? (
            <div className="flex items-center justify-between flex-wrap gap-2">
              <p className="text-sm">
                <span className="font-semibold">{user.phone}</span>{' '}
                <span className="text-green-700 text-xs">✓ подтверждён</span>
              </p>
              <div className="flex gap-2">
                <button type="button" onClick={() => { setChangingPhone(true); setPhoneNote(null); }} className={ghostBtn}>Изменить</button>
                <button type="button" disabled={busy} onClick={detachPhone} className="px-3 py-2 rounded-xl bg-red-50 text-red-600 hover:bg-red-100 text-xs font-semibold">Отвязать</button>
              </div>
            </div>
          ) : !codeInfo ? (
            <div>
              <label className={label}>Номер телефона</label>
              <div className="flex gap-2">
                <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} className={input} />
                <button type="button" disabled={busy || !phone.trim()} onClick={requestCode} className={`${primaryBtn} whitespace-nowrap`}>Получить код</button>
              </div>
              <p className="mt-1.5 text-xs text-[#718096]">Мы отправим SMS с кодом, чтобы подтвердить, что номер ваш.</p>
              {changingPhone && (
                <button type="button" onClick={() => setChangingPhone(false)} className="mt-2 text-xs text-[#718096] hover:underline">Отмена</button>
              )}
            </div>
          ) : (
            <form onSubmit={confirmCode}>
              <label className={label}>Код из SMS для {codeInfo.phone}</label>
              <div className="flex gap-2">
                <input inputMode="numeric" maxLength={6} required autoFocus value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                  className={`${input} tracking-[0.3em] text-center font-semibold`} />
                <button type="submit" disabled={busy} className={`${primaryBtn} whitespace-nowrap`}>Подтвердить</button>
              </div>
              {codeInfo.debugCode && (
                <p className="mt-2 text-xs text-amber-800 bg-amber-50 rounded-lg p-2">
                  SMS-сервис не подключён (режим разработки). Ваш код: <b>{codeInfo.debugCode}</b>
                </p>
              )}
              <button type="button" onClick={() => { setCodeInfo(null); setCode(''); }} className="mt-2 text-xs text-[#718096] hover:underline">
                Изменить номер
              </button>
            </form>
          )}
          <Message note={phoneNote} />
        </div>

        {/* Пароль */}
        <form onSubmit={savePassword} className={card}>
          <h2 className="text-xl font-bold text-[#1A202C] pb-3 mb-4 border-b border-[#EDF2F7]">
            {user.hasPassword ? 'Смена пароля' : 'Задать пароль'}
          </h2>
          <div className="space-y-3">
            {user.hasPassword && (
              <div>
                <label className={label}>Текущий пароль</label>
                <input type="password" autoComplete="current-password" required value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} className={input} />
              </div>
            )}
            <div>
              <label className={label}>Новый пароль</label>
              <input type="password" autoComplete="new-password" required minLength={6} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className={input} />
            </div>
            <div>
              <label className={label}>Повторите новый пароль</label>
              <input type="password" autoComplete="new-password" required value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)}
                className={`${input} ${mismatch ? 'border-red-400' : ''}`} />
              {mismatch && <p className="text-xs text-red-600 mt-1">Пароли не совпадают</p>}
            </div>
          </div>
          <button type="submit" disabled={busy || mismatch} className={`${primaryBtn} mt-4`}>
            {user.hasPassword ? 'Сменить пароль' : 'Сохранить пароль'}
          </button>
          <Message note={passNote} />
        </form>
      </div>
    </div>
  );
};
