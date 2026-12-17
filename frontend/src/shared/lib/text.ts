/**
 * Transforma a mayúsculas un evento de cambio de un input/textarea conservando la posición del cursor.
 * Pensado para `onChange` de campos con prop `uppercase`.
 */
export function toUpperInputValue(element: HTMLInputElement | HTMLTextAreaElement): void {
  const upperValue = element.value.toUpperCase();
  if (upperValue === element.value) {
    return;
  }
  const start = element.selectionStart;
  const end = element.selectionEnd;
  element.value = upperValue;
  if (start !== null && end !== null) {
    element.setSelectionRange(start, end);
  }
}
