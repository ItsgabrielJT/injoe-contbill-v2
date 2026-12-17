// API pública del módulo comprobantes recibidos. Otros módulos importan solo desde "@/modules/comprobantes-recibidos".

// Tipos de dominio
export type * from "./domain/entities";

// Página de comprobantes recibidos (ruta /comprobantes-recibidos).
export { ComprobantesRecibidosPage } from "./presentation/pages/comprobantes-recibidos-page";
