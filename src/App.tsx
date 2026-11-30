import React, { useEffect, useState } from 'react';
import confetti from 'canvas-confetti';
import { AdminPanel } from './components/AdminPanel';
import { Analytics } from './components/Analytics';
import { AuthModal } from './components/AuthModal';
import { Dashboard } from './components/Dashboard';
import { Diary } from './components/Diary';
import { Export } from './components/Export';
import { Footer } from './components/Footer';
import { Header } from './components/Header';
import { LandingPage } from './components/LandingPage';
import { Products } from './components/Products';
import { ProfileView } from './components/Profile';
import { Recipes } from './components/Recipes';
import {
  Backup,
  DiaryEntry,
  MealType,
  Product,
  Profile,
  Recipe,
  Recommendation,
  User,
  WeightEntry,
} from './types';
import { ApiError, api, getToken, setToken } from './api';
import { todayStr } from './utils/date';

export default function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [currentProfile, setCurrentProfile] = useState<Profile | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [diaryEntries, setDiaryEntries] = useState<DiaryEntry[]>([]);
  const [weights, setWeights] = useState<WeightEntry[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [backups, setBackups] = useState<Backup[]>([]);

  const [loading, setLoading] = useState<boolean>(!!getToken());
  const [activeTab, setActiveTab] = useState<string>('dashboard');
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [quickAddMealType, setQuickAddMealType] = useState<MealType | null>(null);
  const [resetToken, setResetToken] = useState<string | null>(null);
  const [newPassword, setNewPassword] = useState('');

  const fail = (e: unknown) => alert(e instanceof Error ? e.message : 'Что-то пошло не так');

  // Загрузка всех данных пользователя с сервера
  const startSession = async (user: User, profile: Profile) => {
    setCurrentUser(user);
    setCurrentProfile(profile);
    const [prods, recs, diary, ws, reco] = await Promise.all([
      api.products(), api.recipes(), api.diary(), api.weights(), api.recommendations(todayStr()),
    ]);
    setProducts(prods);
    setRecipes(recs);
    setDiaryEntries(diary);
    setWeights(ws);
    setRecommendations(reco);
    if (user.role === 'admin') {
      setUsers(await api.adminUsers());
      setBackups(await api.backups());
    } else {
      setUsers([user]);
    }
    setActiveTab('dashboard');
  };

  const finishAuth = async (r: { access: string; user: User; profile: Profile }) => {
    setToken(r.access);
    await startSession(r.user, r.profile);
  };

  // При открытии: восстановить сессию, обработать ссылки из писем и возврат из OAuth
  useEffect(() => {
    (async () => {
      const params = new URLSearchParams(window.location.search);
      const oauth = window.location.pathname.match(/^\/auth\/(vk|yandex)\/callback/);
      try {
        if (params.get('confirm')) {
          await api.confirmEmail(params.get('confirm')!);
          alert('Email подтверждён. Спасибо!');
        }
        if (params.get('reset')) setResetToken(params.get('reset'));
        if (oauth && params.get('code')) {
          await finishAuth(await api.oauthLogin(oauth[1], params.get('code')!));
        } else if (getToken()) {
          const me = await api.me();
          await startSession(me.user, me.profile);
        }
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) setToken(null);
        else if (oauth) fail(e);
      } finally {
        if (window.location.search || oauth) window.history.replaceState({}, '', '/');
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auth
  const handleLogin = async (email: string, password: string): Promise<string | null> => {
    try {
      await finishAuth(await api.login(email, password));
      return null;
    } catch (e) {
      return e instanceof Error ? e.message : 'Ошибка входа';
    }
  };

  const handleRegister = async (data: { email: string; password: string; firstName: string; lastName: string }): Promise<string | null> => {
    try {
      await finishAuth(await api.register(data));
      return null;
    } catch (e) {
      return e instanceof Error ? e.message : 'Ошибка регистрации';
    }
  };

  // Демо-вход (кнопки «Быстрый вход»): использует учётки из seed
  const handleSwitchUser = async (userId: string) => {
    const demo = userId === 'user-admin'
      ? ['admin@pureshque.ru', 'admin12345']
      : ['alexandra@pureshque.ru', 'demo12345'];
    const err = await handleLogin(demo[0], demo[1]);
    if (err) alert(err + '\n(Демо-пользователи создаются командой "python manage.py seed")');
  };

  const handleLogout = () => {
    setToken(null);
    setCurrentUser(null);
    setCurrentProfile(null);
    setUsers([]); setProducts([]); setRecipes([]); setDiaryEntries([]); setWeights([]); setBackups([]);
    setActiveTab('landing');
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.resetPassword(resetToken!, newPassword);
      alert('Пароль изменён. Теперь войдите с новым паролем.');
      setResetToken(null);
      setNewPassword('');
      setAuthModalOpen(true);
    } catch (err) { fail(err); }
  };

  // Diary
  const handleAddDiaryEntry = async (entry: Omit<DiaryEntry, 'id' | 'createdAt'>) => {
    try {
      const created = await api.addDiary(entry);
      setDiaryEntries((prev) => [created, ...prev]);
      setRecommendations(await api.recommendations(todayStr()));
      try { confetti({ particleCount: 25, spread: 60, origin: { y: 0.8 } }); } catch { /* не критично */ }
    } catch (e) { fail(e); }
  };

  const handleDeleteDiaryEntry = async (id: string) => {
    try {
      await api.deleteDiary(id);
      setDiaryEntries((prev) => prev.filter((e) => e.id !== id));
    } catch (e) { fail(e); }
  };

  // Products
  const handleAddProduct = async (product: Omit<Product, 'id' | 'createdAt'>) => {
    try {
      const created = await api.addProduct(product);
      setProducts((prev) => [created, ...prev]);
    } catch (e) { fail(e); }
  };

  const handleDeleteProduct = async (id: string) => {
    try {
      await api.deleteProduct(id);
      setProducts((prev) => prev.filter((p) => p.id !== id));
    } catch (e) { fail(e); }
  };

  const handleProductImage = async (id: string, file: File | null): Promise<Product | null> => {
    try {
      const updated = file ? await api.uploadProductImage(id, file) : await api.removeProductImage(id);
      setProducts((prev) => prev.map((p) => (p.id === id ? updated : p)));
      return updated;
    } catch (e) { fail(e); return null; }
  };

  // Recipes
  const handleAddRecipe = async (recipe: Omit<Recipe, 'id' | 'createdAt' | 'updatedAt'>) => {
    try {
      const created = await api.addRecipe(recipe);
      setRecipes((prev) => [created, ...prev]);
      try { confetti({ particleCount: 40, spread: 70, origin: { y: 0.7 } }); } catch { /* не критично */ }
    } catch (e) { fail(e); }
  };

  const handleUpdateRecipe = async (id: string, recipe: Partial<Recipe>) => {
    try {
      const updated = await api.updateRecipe(id, recipe);
      setRecipes((prev) => prev.map((r) => (r.id === id ? updated : r)));
    } catch (e) { fail(e); }
  };

  const handleDeleteRecipe = async (id: string) => {
    try {
      await api.deleteRecipe(id);
      setRecipes((prev) => prev.filter((r) => r.id !== id));
    } catch (e) { fail(e); }
  };

  const handleRecipeImage = async (id: string, file: File | null): Promise<Recipe | null> => {
    try {
      const updated = file ? await api.uploadRecipeImage(id, file) : await api.removeRecipeImage(id);
      setRecipes((prev) => prev.map((r) => (r.id === id ? updated : r)));
      return updated;
    } catch (e) { fail(e); return null; }
  };

  const handleAddRecipeToDiary = async (recipe: Recipe, servings: number) => {
    if (!currentUser) return;
    await handleAddDiaryEntry({
      userId: currentUser.id,
      date: todayStr(),
      mealType: 'lunch',
      recipeId: recipe.id,
      productName: recipe.title,
      servings,
      calories: Math.round(recipe.caloriesPerServing * servings),
      proteins: Math.round(recipe.proteinsPerServing * servings * 10) / 10,
      fats: Math.round(recipe.fatsPerServing * servings * 10) / 10,
      carbs: Math.round(recipe.carbsPerServing * servings * 10) / 10,
    });
    setActiveTab('diary');
  };

  // Weight & profile
  const handleAddWeight = async (weight: Omit<WeightEntry, 'id'>) => {
    try {
      const created = await api.addWeight(weight);
      setWeights((prev) => [...prev, created]);
      const me = await api.me();
      setCurrentProfile(me.profile);
      setRecommendations(await api.recommendations(todayStr()));
    } catch (e) { fail(e); }
  };

  const handleDeleteWeight = async (id: string) => {
    try {
      await api.deleteWeight(id);
      setWeights((prev) => prev.filter((w) => w.id !== id));
    } catch (e) { fail(e); }
  };

  const handleUpdateProfile = async (updated: Profile) => {
    try {
      setCurrentProfile(await api.saveProfile(updated));
    } catch (e) { fail(e); }
  };

  // Admin
  const handleToggleUserActive = async (userId: string) => {
    const u = users.find((x) => x.id === userId);
    if (!u) return;
    try {
      const updated = await api.adminUpdateUser(userId, { isActive: !u.isActive });
      setUsers((prev) => prev.map((x) => (x.id === userId ? updated : x)));
    } catch (e) { fail(e); }
  };

  const handleDeleteUser = async (userId: string) => {
    try {
      await api.adminDeleteUser(userId);
      setUsers((prev) => prev.filter((u) => u.id !== userId));
    } catch (e) { fail(e); }
  };

  const handleCreateBackup = async () => {
    try {
      const b = await api.createBackup();
      setBackups((prev) => [b, ...prev]);
    } catch (e) { fail(e); }
  };

  const handleRestoreBackup = async (backupId: string) => {
    try {
      await api.restoreBackup(backupId);
      alert('База восстановлена. Войдите заново.');
      handleLogout();
    } catch (e) { fail(e); }
  };

  const handleDismissRecommendation = (id: string) =>
    setRecommendations((prev) => prev.map((r) => (r.id === id ? { ...r, isRead: true } : r)));

  // «Сбросить демо-данные» в профиле теперь просто перечитывает данные с сервера
  const handleResetData = async () => {
    if (currentUser && currentProfile) await startSession(currentUser, currentProfile).catch(fail);
  };

  const todayEntries = diaryEntries.filter((e) => e.date === todayStr());

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-[#546E7A]">Загрузка…</div>;
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF8F5] text-[#2D312E]">
      <Header
        currentUser={currentUser}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenAuth={() => setAuthModalOpen(true)}
        onLogout={handleLogout}
        onSwitchUser={handleSwitchUser}
        allUsers={currentUser ? [currentUser] : []}
      />

      <main className="grow">
        {(!currentUser || activeTab === 'landing') && (
          <LandingPage
            onOpenAuth={() => setAuthModalOpen(true)}
            onQuickDemoLogin={(id) => handleSwitchUser(id)}
            onCalculateQuick={() => setAuthModalOpen(true)}
          />
        )}

        {currentUser && currentProfile && (
          <>
            {activeTab === 'dashboard' && (
              <Dashboard
                currentUser={currentUser}
                profile={currentProfile}
                todayEntries={todayEntries}
                recommendations={recommendations}
                weights={weights}
                onNavigate={(tab) => setActiveTab(tab)}
                onOpenAddModal={(meal) => {
                  setQuickAddMealType((meal as MealType) || 'breakfast');
                  setActiveTab('diary');
                }}
                onDismissRecommendation={handleDismissRecommendation}
              />
            )}

            {activeTab === 'diary' && (
              <Diary
                currentUser={currentUser}
                profile={currentProfile}
                diaryEntries={diaryEntries}
                products={products}
                recipes={recipes}
                onAddEntry={handleAddDiaryEntry}
                onDeleteEntry={handleDeleteDiaryEntry}
                initialMealTypeModal={quickAddMealType}
                onCloseInitialMealModal={() => setQuickAddMealType(null)}
              />
            )}

            {activeTab === 'products' && (
              <Products
                currentUser={currentUser}
                products={products}
                onAddProduct={handleAddProduct}
                onDeleteProduct={handleDeleteProduct}
                onProductImage={handleProductImage}
                onSelectForDiary={() => setActiveTab('diary')}
              />
            )}

            {activeTab === 'recipes' && (
              <Recipes
                currentUser={currentUser}
                recipes={recipes}
                products={products}
                onAddRecipe={handleAddRecipe}
                onUpdateRecipe={handleUpdateRecipe}
                onDeleteRecipe={handleDeleteRecipe}
                onRecipeImage={handleRecipeImage}
                onAddRecipeToDiary={handleAddRecipeToDiary}
              />
            )}

            {activeTab === 'analytics' && (
              <Analytics
                currentUser={currentUser}
                profile={currentProfile}
                diaryEntries={diaryEntries}
                weights={weights}
                onAddWeight={handleAddWeight}
                onDeleteWeight={handleDeleteWeight}
              />
            )}

            {activeTab === 'export' && (
              <Export
                currentUser={currentUser}
                profile={currentProfile}
                diaryEntries={diaryEntries}
                recipes={recipes}
                weights={weights}
              />
            )}

            {activeTab === 'profile' && (
              <ProfileView
                currentUser={currentUser}
                profile={currentProfile}
                onUpdateProfile={handleUpdateProfile}
                onResetData={handleResetData}
              />
            )}

            {activeTab === 'admin' && currentUser.role === 'admin' && (
              <AdminPanel
                currentUser={currentUser}
                users={users}
                products={products}
                recipes={recipes}
                backups={backups}
                onToggleUserActive={handleToggleUserActive}
                onDeleteUser={handleDeleteUser}
                onDeleteProduct={handleDeleteProduct}
                onDeleteRecipe={handleDeleteRecipe}
                onCreateBackup={handleCreateBackup}
                onRestoreBackup={handleRestoreBackup}
              />
            )}
          </>
        )}
      </main>

      <Footer onNavigate={(tab) => setActiveTab(tab)} />

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onLogin={handleLogin}
        onRegister={handleRegister}
        onQuickSelectUser={handleSwitchUser}
      />

      {resetToken && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form onSubmit={handleResetPassword} className="bg-white rounded-2xl max-w-sm w-full p-6 space-y-3">
            <h3 className="text-lg font-bold">Новый пароль</h3>
            <input
              type="password"
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Не короче 6 символов"
              className="w-full px-3 py-2 rounded-xl border border-[#CBD5E1] text-sm"
            />
            <div className="flex gap-2">
              <button type="submit" className="flex-1 py-2 rounded-xl bg-[#4CAF50] text-white text-sm font-bold">Сохранить</button>
              <button type="button" onClick={() => setResetToken(null)} className="px-4 py-2 rounded-xl border text-sm">Отмена</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
