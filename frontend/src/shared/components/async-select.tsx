"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import {
  Combobox,
  ComboboxContent,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/shared/components/ui/combobox";
import { useDebouncedValue } from "@/shared/hooks/use-debounced-value";
import { cn } from "@/shared/lib/utils";
import { fieldControlClass } from "./field-styles";

const SEARCH_DEBOUNCE_MS = 300;

/** Compara textos sin tildes, sin distinción de mayúsculas y con trim. */
function sameText(a: string, b: string): boolean {
  return normalizeText(a) === normalizeText(b);
}

function normalizeText(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .trim()
    .toLowerCase();
}

function defaultCreateLabel(text: string): string {
  return `Usar "${text}" (nuevo)`;
}

export interface AsyncSelectProps<TItem> {
  /** Valor seleccionado (id o código). */
  value: string | number | null;
  /** Etiqueta del valor seleccionado cuando no está en los resultados actuales. */
  selectedLabel?: string | null;
  onChange: (item: TItem | null) => void;
  /** Búsqueda remota; se llama solo con texto de al menos `minChars`. */
  fetcher: (search: string) => Promise<TItem[]>;
  getValue: (item: TItem) => string | number;
  getLabel: (item: TItem) => string;
  /** Prefijo de la query de TanStack; el texto buscado se agrega al final. */
  queryKey: readonly unknown[];
  minChars?: number;
  placeholder?: string;
  disabled?: boolean;
  clearable?: boolean;
  id?: string;
  ariaInvalid?: boolean;
  emptyText?: string;
  className?: string;
  uppercase?: boolean;
  /** Permite usar un texto que no está en los resultados (p. ej. catálogo que se crea al guardar). */
  allowCreate?: boolean;
  /** Construye el ítem seleccionado a partir del texto escrito (requerido con `allowCreate`). */
  createItem?: (text: string) => TItem;
  /** Etiqueta del ítem para usar el texto escrito como nuevo. */
  createLabel?: (text: string) => string;
}

/** Select con búsqueda remota (debounce 300 ms) sobre ui/combobox y TanStack Query. */
export function AsyncSelect<TItem>({
  value,
  selectedLabel,
  onChange,
  fetcher,
  getValue,
  getLabel,
  queryKey,
  minChars = 3,
  placeholder = "Buscar…",
  disabled = false,
  clearable = false,
  id,
  ariaInvalid,
  emptyText = "Sin resultados",
  className,
  uppercase = false,
  allowCreate = false,
  createItem,
  createLabel = defaultCreateLabel,
}: AsyncSelectProps<TItem>) {
  const [editing, setEditing] = useState(false);
  const [inputText, setInputText] = useState("");
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState<TItem | null>(null);
  const debouncedSearch = useDebouncedValue(search, SEARCH_DEBOUNCE_MS);
  const trimmedSearch = debouncedSearch.trim();
  const canSearch = search.trim().length >= minChars && trimmedSearch.length >= minChars;
  const canCreate = allowCreate && createItem !== undefined;

  const query = useQuery({
    queryKey: [...queryKey, "search", trimmedSearch],
    queryFn: () => fetcher(trimmedSearch),
    enabled: canSearch,
  });
  const items: TItem[] = canSearch ? (query.data ?? []) : [];

  const typedText = search.trim();
  const searchSettled = !query.isFetching && debouncedSearch === search;
  const hasExactMatch = items.some((item) => sameText(getLabel(item), typedText));
  const showCreate = canCreate && typedText.length >= minChars && searchSettled && !hasExactMatch;

  function labelFor(itemValue: string | number): string {
    if (picked && getValue(picked) === itemValue) {
      return getLabel(picked);
    }
    const found = items.find((item) => getValue(item) === itemValue);
    if (found) {
      return getLabel(found);
    }
    if (itemValue === value && selectedLabel) {
      return selectedLabel;
    }
    return String(itemValue);
  }

  function commitCreated(text: string) {
    if (!createItem) {
      return;
    }
    const item = createItem(text);
    setPicked(item);
    setEditing(false);
    onChange(item);
  }

  /** Al perder foco o pulsar Enter sin elegir: conserva el texto escrito como valor. */
  function commitTypedText() {
    if (!canCreate || !editing) {
      return;
    }
    const text = search.trim();
    if (text.length < minChars) {
      setEditing(false);
      return;
    }
    if (typeof value === "string" && value === text) {
      setEditing(false);
      return;
    }
    const existing = items.find((item) => sameText(getLabel(item), text));
    if (existing) {
      setPicked(existing);
      setEditing(false);
      onChange(existing);
      return;
    }
    commitCreated(text);
  }

  const textoMostrado = editing ? inputText : value === null ? "" : labelFor(value);
  const displayText = uppercase ? textoMostrado.toUpperCase() : textoMostrado;

  let status: ReactNode = null;
  if (search.trim().length < minChars) {
    status = `Escribe al menos ${minChars} caracteres`;
  } else if (query.isError) {
    status = "No se pudo completar la búsqueda.";
  } else if (query.isFetching || debouncedSearch !== search) {
    status = (
      <span className="flex items-center gap-2">
        <span className="size-3 animate-spin rounded-full border-2 border-muted-foreground border-t-transparent" aria-hidden="true" />
        Buscando…
      </span>
    );
  } else if (items.length === 0 && !showCreate) {
    status = emptyText;
  }

  return (
    <div className={cn("w-full", className)}>
      <Combobox
        value={value}
        inputValue={displayText}
        disabled={disabled}
        filter={null}
        itemToStringLabel={labelFor}
        onInputValueChange={(text, details) => {
          if (details.reason === "input-change" || details.reason === "input-clear") {
            const nextText = uppercase ? text.toUpperCase() : text;
            setEditing(true);
            setInputText(nextText);
            setSearch(nextText);
            if (canCreate && details.reason === "input-change" && nextText.trim() === "" && value !== null) {
              setPicked(null);
              onChange(null);
            }
          } else {
            setEditing(false);
          }
        }}
        onValueChange={(next) => {
          if (next === null) {
            setPicked(null);
            onChange(null);
            return;
          }
          const item = items.find((candidate) => getValue(candidate) === next) ?? (picked && getValue(picked) === next ? picked : null);
          if (item) {
            setPicked(item);
            setEditing(false);
            onChange(item);
            return;
          }
          if (showCreate && next === typedText) {
            commitCreated(typedText);
          }
        }}
      >
        <ComboboxInput
          id={id}
          maxLength={100}
          placeholder={placeholder}
          showClear={clearable}
          aria-invalid={ariaInvalid || undefined}
          className={cn(fieldControlClass, "h-10 w-full rounded-xl p-0 placeholder:normal-case")}
          onBlur={() => {
            commitTypedText();
          }}
          onKeyDown={(event) => {
            // Con un ítem resaltado, Enter lo elige el propio combobox.
            if (canCreate && event.key === "Enter" && !event.currentTarget.getAttribute("aria-activedescendant")) {
              commitTypedText();
            }
          }}
        />
        <ComboboxContent>
          {status !== null ? <div className="px-2.5 py-2 text-sm text-muted-foreground">{status}</div> : null}
          <ComboboxList>
            {items.map((item) => (
              <ComboboxItem key={String(getValue(item))} value={getValue(item)} className="uppercase">
                {getLabel(item)}
              </ComboboxItem>
            ))}
            {showCreate ? (
              <ComboboxItem key="__async-select-create__" value={typedText}>
                {createLabel(typedText)}
              </ComboboxItem>
            ) : null}
          </ComboboxList>
        </ComboboxContent>
      </Combobox>
    </div>
  );
}
