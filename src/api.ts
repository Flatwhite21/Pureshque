import { Backup, DiaryEntry, Product, Profile, Recipe, Recommendation, User, WeightEntry } from './types';

const TOKEN_KEY = 'pureshque_access';
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t: string | null) =>
  t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request(path: string, method = 'GET', body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch('/api' + path, { method, headers, body: payload });
  } catch {
    throw new ApiError('Нет связи с сервером. Запущен ли backend?', 0);
  }
  if (!res.ok) {
    let msg = 'Ошибка сервера';
    try {
      const j = await res.json();
      msg = j.error || j.detail || msg;
    } catch { /* пустой ответ */ }
    throw new ApiError(msg, res.status);
  }
  return res;
}

async function json<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const res = await request(path, method, body);
  return res.status === 204 ? (undefined as T) : res.json();
}

async function download(path: string, filename: string) {
  const blob = await (await request(path)).blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export interface AuthResult { access: string; user: User; profile: Profile }
export interface PhoneCodeResult { ok: boolean; phone: string; sent: boolean; debugCode?: string | null }
export interface OAuthStart { url: string; verifier?: string; state?: string }

export const api = {
  // авторизация
  login: (email: string, password: string) => json<AuthResult>('/auth/login/', 'POST', { email, password }),
  register: (d: { email: string; password: string; passwordConfirm: string; firstName: string; lastName: string }) =>
    json<AuthResult>('/auth/register/', 'POST', d),
  me: () => json<{ user: User; profile: Profile }>('/auth/me/'),
  confirmEmail: (token: string) => json('/auth/confirm/', 'POST', { token }),
  forgot: (email: string) => json('/auth/password-reset/', 'POST', { email }),
  resetPassword: (token: string, password: string, passwordConfirm: string) =>
    json('/auth/password-reset/confirm/', 'POST', { token, password, passwordConfirm }),
  phoneRequest: (phone: string) => json<PhoneCodeResult>('/auth/phone/request/', 'POST', { phone }),
  phoneVerify: (phone: string, code: string, firstName?: string) =>
    json<AuthResult>('/auth/phone/verify/', 'POST', { phone, code, firstName }),
  oauthUrl: (provider: string) => json<OAuthStart>(`/auth/oauth/${provider}/url/`),
  oauthLogin: (provider: string, d: { code: string; verifier?: string; state?: string; deviceId?: string }) =>
    json<AuthResult>(`/auth/oauth/${provider}/`, 'POST', d),
  // аккаунт
  updateAccount: (d: { firstName: string; lastName: string; email: string }) => json<User>('/account/', 'PUT', d),
  changePassword: (d: { oldPassword?: string; newPassword: string; confirmPassword: string }) =>
    json<AuthResult>('/account/password/', 'POST', d),
  accountPhoneRequest: (phone: string) => json<PhoneCodeResult>('/account/phone/', 'POST', { phone }),
  accountPhoneConfirm: (phone: string, code: string) => json<User>('/account/phone/?step=confirm', 'POST', { phone, code }),
  removePhone: () => json<User>('/account/phone/', 'DELETE'),
  uploadAvatar: (file: File) => { const f = new FormData(); f.append('image', file); return json<User>('/account/avatar/', 'POST', f); },
  removeAvatar: () => json<User>('/account/avatar/', 'DELETE'),
  resendConfirmation: () => json('/account/resend-confirmation/', 'POST'),
  // профиль
  saveProfile: (p: Profile) => json<Profile>('/profile/', 'PUT', p),
  // продукты
  products: () => json<Product[]>('/products/'),
  addProduct: (p: Partial<Product>) => json<Product>('/products/', 'POST', p),
  deleteProduct: (id: string) => json(`/products/${id}/`, 'DELETE'),
  searchExternal: (q: string) => json<Partial<Product>[]>(`/products/external/?q=${encodeURIComponent(q)}`),
  uploadProductImage: (id: string, file: File) => { const f = new FormData(); f.append('image', file); return json<Product>(`/products/${id}/image/`, 'POST', f); },
  removeProductImage: (id: string) => json<Product>(`/products/${id}/image/`, 'DELETE'),
  // рецепты
  recipes: () => json<Recipe[]>('/recipes/'),
  addRecipe: (r: Partial<Recipe>) => json<Recipe>('/recipes/', 'POST', r),
  updateRecipe: (id: string, r: Partial<Recipe>) => json<Recipe>(`/recipes/${id}/`, 'PUT', r),
  deleteRecipe: (id: string) => json(`/recipes/${id}/`, 'DELETE'),
  uploadRecipeImage: (id: string, file: File) => { const f = new FormData(); f.append('image', file); return json<Recipe>(`/recipes/${id}/image/`, 'POST', f); },
  removeRecipeImage: (id: string) => json<Recipe>(`/recipes/${id}/image/`, 'DELETE'),
  exportRecipesXlsx: () => download('/export/recipes/', 'Pureshque_Рецепты.xlsx'),
  // дневник и вес
  diary: () => json<DiaryEntry[]>('/diary/'),
  addDiary: (e: Partial<DiaryEntry>) => json<DiaryEntry>('/diary/', 'POST', e),
  deleteDiary: (id: string) => json(`/diary/${id}/`, 'DELETE'),
  weights: () => json<WeightEntry[]>('/weight/'),
  addWeight: (w: Partial<WeightEntry>) => json<WeightEntry>('/weight/', 'POST', w),
  deleteWeight: (id: string) => json(`/weight/${id}/`, 'DELETE'),
  recommendations: (date: string) => json<Recommendation[]>(`/analytics/recommendations/?date=${date}`),
  // админ
  adminUsers: () => json<User[]>('/admin/users/'),
  adminUpdateUser: (id: string, d: Partial<User>) => json<User>(`/admin/users/${id}/`, 'PATCH', d),
  adminDeleteUser: (id: string) => json(`/admin/users/${id}/`, 'DELETE'),
  backups: () => json<Backup[]>('/admin/backups/'),
  createBackup: () => json<Backup>('/admin/backups/', 'POST'),
  restoreBackup: (id: string) => json(`/admin/backups/${id}/restore/`, 'POST'),
};
