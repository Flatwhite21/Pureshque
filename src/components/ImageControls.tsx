import React, { useRef } from 'react';

interface Props {
  hasImage: boolean;
  onUpload: (file: File) => void;
  onRemove: () => void;
}

// Кнопки «Загрузить / заменить / удалить фото» для продукта или рецепта
export const ImageControls: React.FC<Props> = ({ hasImage, onUpload, onRemove }) => {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="flex gap-2 mb-3">
      <input
        ref={input}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onUpload(f);
          e.target.value = '';
        }}
      />
      <button type="button" onClick={() => input.current?.click()} className="px-3 py-1.5 rounded-lg border border-[#CBD5E1] text-xs font-semibold text-[#4A5568] hover:bg-[#F1F5F9]">
        {hasImage ? 'Заменить фото' : 'Добавить фото'}
      </button>
      {hasImage && (
        <button type="button" onClick={onRemove} className="px-3 py-1.5 rounded-lg bg-red-50 text-red-600 text-xs font-semibold hover:bg-red-100">
          Удалить фото
        </button>
      )}
    </div>
  );
};
