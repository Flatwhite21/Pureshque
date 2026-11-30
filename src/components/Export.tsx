import { api } from '../api';
import { addDays, todayStr } from '../utils/date';
import React, { useState } from 'react';
import {
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  FileSpreadsheet,
  FileText,
  Loader2,
  Printer,
  Sparkles,
} from 'lucide-react';
import { DiaryEntry, Profile, Recipe, User, WeightEntry } from '../types';
import { printAnalyticsReport, printDiaryRangeReport } from '../utils/export';

interface ExportProps {
  currentUser: User;
  profile: Profile;
  diaryEntries: DiaryEntry[];
  recipes: Recipe[];
  weights: WeightEntry[];
}

interface ExportTaskItem {
  id: string;
  name: string;
  type: 'diary_pdf' | 'recipes_xlsx' | 'analytics_pdf';
  date: string;
  status: 'pending' | 'processing' | 'done';
  fileSize: string;
}

export const Export: React.FC<ExportProps> = ({
  currentUser,
  profile,
  diaryEntries,
  recipes,
  weights,
}) => {
  const [diaryFrom, setDiaryFrom] = useState<string>(addDays(todayStr(), -6));
  const [diaryTo, setDiaryTo] = useState<string>(todayStr());
  const [tasks, setTasks] = useState<ExportTaskItem[]>([]);
  const addTask = (name: string, type: ExportTaskItem['type']) =>
    setTasks((prev) => [
      { id: `task-${Date.now()}`, name, type, date: new Date().toLocaleTimeString('ru-RU').slice(0, 5), status: 'done', fileSize: '—' },
      ...prev,
    ]);

  const [loadingType, setLoadingType] = useState<string | null>(null);

  const handleExportDiary = () => {
    printDiaryRangeReport(diaryEntries, diaryFrom, diaryTo, profile, `${currentUser.firstName} ${currentUser.lastName}`);
    addTask(`Pureshque_Дневник_${diaryFrom}_${diaryTo}.pdf`, 'diary_pdf');
  };

  const handleExportRecipes = async () => {
    setLoadingType('recipes');
    try {
      await api.exportRecipesXlsx();
      addTask(`Pureshque_Рецепты_${todayStr()}.xlsx`, 'recipes_xlsx');
    } catch (e) {
      alert(e instanceof Error ? e.message : 'Не удалось выгрузить файл');
    } finally {
      setLoadingType(null);
    }
  };

  // Отчёт по последним 30 дням — считаем по реальным записям дневника
  const handleExportAnalytics = () => {
    const byDay: Record<string, { c: number; p: number; f: number; u: number }> = {};
    diaryEntries.forEach((e) => {
      const d = (byDay[e.date] ||= { c: 0, p: 0, f: 0, u: 0 });
      d.c += e.calories; d.p += e.proteins; d.f += e.fats; d.u += e.carbs;
    });
    const dates = Object.keys(byDay).sort().slice(-30);
    const n = Math.max(1, dates.length);
    const avg = (k: 'c' | 'p' | 'f' | 'u') => Math.round(dates.reduce((s, d) => s + byDay[d][k], 0) / n);
    const cals = dates.map((d) => byDay[d].c);
    printAnalyticsReport(`${currentUser.firstName} ${currentUser.lastName}`, profile, weights, 'Последние 30 дней', {
      avgCalories: avg('c'), avgProteins: avg('p'), avgFats: avg('f'), avgCarbs: avg('u'),
      minCalories: cals.length ? Math.round(Math.min(...cals)) : 0,
      maxCalories: cals.length ? Math.round(Math.max(...cals)) : 0,
      daysCount: dates.length,
    });
    addTask(`Pureshque_Аналитика_${todayStr()}.pdf`, 'analytics_pdf');
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-in fade-in-50 duration-200">
      <div>
        <h1 className="text-3xl font-extrabold text-[#1B5E20] tracking-tight">Экспорт данных и отчётов</h1>
        <p className="text-sm text-[#546E7A] mt-1">
          Выгрузка дневника для диетолога в PDF, базы рецептов в Excel и сводной аналитики
        </p>
      </div>

      {/* 3 Main Export Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Card 1: Diary PDF */}
        <div className="bg-white rounded-2xl p-6 border border-[#E0E7DE] shadow-xs flex flex-col justify-between hover:border-[#81C784] transition-all">
          <div>
            <div className="w-12 h-12 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-4">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-lg text-[#1A202C]">Дневник питания в PDF</h3>
            <p className="text-xs text-[#718096] mt-1 leading-relaxed">
              Печатный протокол приемов пищи за выбранный период: завтрак, обед, ужин, перекусы с итоговым КБЖУ и полем для подписи диетолога.
            </p>

            <div className="mt-4">
              <label className="block text-[11px] font-semibold text-[#546E7A] uppercase mb-1">
                Период рациона (с — по):
              </label>
              <div className="flex gap-2">
                <input type="date" value={diaryFrom} onChange={(e) => setDiaryFrom(e.target.value)} className="w-full px-3 py-1.5 rounded-xl border border-[#CBD5E1] text-xs font-semibold" />
                <input type="date" value={diaryTo} onChange={(e) => setDiaryTo(e.target.value)} className="w-full px-3 py-1.5 rounded-xl border border-[#CBD5E1] text-xs font-semibold" />
              </div>
            </div>
          </div>

          <button
            onClick={handleExportDiary}
            disabled={loadingType === 'diary'}
            className="mt-6 w-full py-2.5 px-4 rounded-xl bg-[#4CAF50] hover:bg-[#43A047] disabled:opacity-60 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-sm transition-all"
          >
            {loadingType === 'diary' ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Printer className="w-4 h-4" />
            )}
            Сформировать PDF дневника
          </button>
        </div>

        {/* Card 2: Recipes Excel/XLSX */}
        <div className="bg-white rounded-2xl p-6 border border-[#E0E7DE] shadow-xs flex flex-col justify-between hover:border-[#81C784] transition-all">
          <div>
            <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-4">
              <FileSpreadsheet className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-lg text-[#1A202C]">База рецептов в Excel (XLSX)</h3>
            <p className="text-xs text-[#718096] mt-1 leading-relaxed">
              Таблица всех сохраненных блюд с ингредиентным составом, граммовками, калорийностью на 100 г и на порцию.
            </p>

            <div className="mt-4 p-3 rounded-xl bg-[#FAF8F5] border border-[#EAEFE8] text-xs text-[#546E7A]">
              Всего рецептов в выгрузке: <strong>{recipes.length} шт.</strong>
              <div className="text-[10px] text-[#9E9E9E] mt-0.5">Кодировка UTF-8 BOM для Microsoft Excel</div>
            </div>
          </div>

          <button
            onClick={handleExportRecipes}
            disabled={loadingType === 'recipes'}
            className="mt-6 w-full py-2.5 px-4 rounded-xl bg-[#2E7D32] hover:bg-[#1B5E20] disabled:opacity-60 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-sm transition-all"
          >
            {loadingType === 'recipes' ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Выгрузить XLSX файл
          </button>
        </div>

        {/* Card 3: Analytics PDF */}
        <div className="bg-white rounded-2xl p-6 border border-[#E0E7DE] shadow-xs flex flex-col justify-between hover:border-[#81C784] transition-all">
          <div>
            <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center mb-4">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-lg text-[#1A202C]">Аналитический отчёт PDF</h3>
            <p className="text-xs text-[#718096] mt-1 leading-relaxed">
              Полный медицинский сводный отчёт с диаграммами калорий, балансом белков/жиров/углеводов и историей изменения веса.
            </p>

            <div className="mt-4 p-3 rounded-xl bg-[#FAF8F5] border border-[#EAEFE8] text-xs text-[#546E7A]">
              Включает: <strong>Статистику, экстремумы и динамику веса</strong>
            </div>
          </div>

          <button
            onClick={handleExportAnalytics}
            disabled={loadingType === 'analytics'}
            className="mt-6 w-full py-2.5 px-4 rounded-xl bg-[#1565C0] hover:bg-[#0D47A1] disabled:opacity-60 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-sm transition-all"
          >
            {loadingType === 'analytics' ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Сформировать отчет аналитики
          </button>
        </div>
      </div>

      {/* Celery Background Tasks Simulation Queue */}
      <div className="bg-white rounded-2xl border border-[#E0E7DE] p-6 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Clock className="w-5 h-5 text-[#4CAF50]" />
            <h3 className="font-bold text-lg text-[#1A202C]">Очередь фоновых задач экспорта (Celery)</h3>
          </div>
          <span className="text-xs text-[#718096]">Файлы хранятся 7 дней</span>
        </div>

        <div className="divide-y divide-[#EDF2F7] border border-[#E2E8F0] rounded-xl overflow-hidden">
          {tasks.map((task) => (
            <div key={task.id} className="p-3.5 flex items-center justify-between hover:bg-[#F8FAFC] transition-colors text-xs">
              <div className="flex items-center gap-3">
                <span className="p-1.5 rounded-lg bg-emerald-50 text-emerald-600">
                  <CheckCircle2 className="w-4 h-4" />
                </span>
                <div>
                  <div className="font-semibold text-[#2D3748]">{task.name}</div>
                  <div className="text-[10px] text-[#A0AEC0]">
                    Сформирован: {task.date} &bull; Размер: {task.fileSize}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-semibold text-[10px]">
                  Готово
                </span>
                <button
                  onClick={() => {
                    if (task.type === 'recipes_xlsx') {
                      handleExportRecipes();
                    } else if (task.type === 'diary_pdf') {
                      handleExportDiary();
                    } else {
                      handleExportAnalytics();
                    }
                  }}
                  className="px-2.5 py-1 rounded-lg border border-[#CBD5E1] hover:bg-[#F1F5F9] text-[#4A5568] font-semibold text-[11px] flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" />
                  Скачать
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
