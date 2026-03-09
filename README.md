# Módulo de Gestión Bancaria para Odoo 19

## 📋 Descripción

Módulo de gestión cajas de ahorro y crédito que permite administrar cuentas de clientes, transacciones, préstamos con flujo de aprobación, cálculo automático de intereses y generación de reportes.

## 🚀 Características Principales

### 💰 Gestión de Cuentas
- Creación y administración de cuentas de clientes
- Tipos de cuenta: Ahorros, Corriente, Empresarial
- Cálculo automático de saldos y saldos disponibles
- Sistema de retenciones de fondos
- Estados: Borrador, Activa, Suspendida, Cerrada

### 💳 Transacciones
- Operaciones: Depósitos, Retiros, Transferencias
- Registro de intereses y comisiones
- Integración automática con contabilidad
- Generación automática de asientos contables
- Validación de fondos suficientes

### 🏦 Gestión de Préstamos
- Solicitud y aprobación de préstamos
- Tipos: Personal, Empresarial, Hipotecario, Automotriz
- Cálculo automático de amortización
- Generación de calendario de pagos
- Flujo de aprobación multinivel
- Control de préstamos vencidos y cálculo de moras
- Estados: Borrador → Pendiente → Aprobado → Activo → Pagado

### 📊 Cálculo de Intereses
- Configuración flexible de tasas por tipo de cuenta
- Métodos: Interés Simple e Interés Compuesto
- Cálculo automático programado (cron diario)
- Capitalización: Diaria, Mensual, Trimestral, Anual

### 🏢 Soporte Multi-Compañía
- Aislamiento completo de datos entre compañías
- Reglas de acceso automáticas por compañía
- Secuencias independientes por compañía
- Validación de consistencia entre cuentas

## 📦 Instalación

### Requisitos
- Odoo 19.0
- Módulo `account` (Contabilidad)
- Módulo `mail` (Mensajería)

### Pasos de Instalación

1. Copiar la carpeta `eps_banking` en el directorio de addons de Odoo:
```bash
cp -r eps_banking /path/to/odoo/addons/
```

2. Actualizar la lista de aplicaciones:
- Ir a Aplicaciones
- Hacer clic en "Actualizar lista de aplicaciones"

3. Buscar "Gestión Bancaria" e instalar el módulo

## 🔧 Configuración Inicial

### 1. Grupos de Seguridad
Asignar usuarios a los grupos correspondientes:
- **Usuario Bancario**: Acceso básico, crear transacciones
- **Gerente Bancario**: Gestionar cuentas, aprobar préstamos pequeños
- **Director Bancario**: Acceso completo, aprobar todos los préstamos

### 2. Configuración Contable
Para cada compañía, configurar:
- Diario
- Cuentas contables para:
  - Activos cuentas (débito/crédito)
  - Préstamos por cobrar
  - Ingresos por intereses

### 3. Configuración de Intereses
Ir a: Bancario → Configuración → Configuración de Intereses
- Crear configuraciones por tipo de cuenta
- Definir tasas de interés
- Seleccionar método de cálculo

## 📖 Uso del Módulo

### Crear una Cuenta Bancaria
1. Ir a: Bancario → Operaciones → Cuentas
2. Hacer clic en "Crear"
3. Completar información del cliente y configuración
4. Configurar cuentas contables
5. Hacer clic en "Activar"

### Registrar una Transacción
1. Ir a: Bancario → Operaciones → Transacciones
2. Hacer clic en "Crear"
3. Seleccionar cuenta y tipo de transacción
4. Ingresar monto y descripción
5. Hacer clic en "Publicar"
   - Se crea automáticamente el asiento contable

### Gestionar un Préstamo

#### Solicitar Préstamo
1. Ir a: Bancario → Préstamos → Préstamos
2. Hacer clic en "Crear"
3. Completar información:
   - Cliente y cuenta de desembolso
   - Monto, tasa de interés, plazo
   - Propósito y garantía
4. El sistema calcula automáticamente:
   - Pago periódico
   - Interés total
   - Monto total

#### Aprobar Préstamo
1. Hacer clic en "Enviar para Aprobación"
2. Gerente/Director hace clic en "Aprobar"
3. Hacer clic en "Desembolsar"
   - Se genera el calendario de pagos
   - Se crea transacción de desembolso
   - Se genera asiento contable

#### Procesar Pago
1. Ir a: Bancario → Préstamos → Pagos de Préstamos
2. Seleccionar pago programado
3. Hacer clic en "Pagar"
   - Se crea transacción
   - Se genera asiento contable
   - Se actualiza saldo pendiente

## 🤖 Tareas Automatizadas (Cron)

### Activas por Defecto
- **Calcular Intereses Diarios**: Ejecuta diariamente a las 00:00
- **Verificar Pagos Vencidos**: Ejecuta diariamente, marca pagos vencidos
- **Liberar Retenciones Expiradas**: Ejecuta diariamente

### Inactivas (Activar si se necesita)
- **Recordatorio de Pagos Próximos**: Notifica 3 días antes del vencimiento
- **Resumen Diario de Transacciones**: Genera resumen diario

## 📊 Reportes Disponibles

### Estado de Cuenta
- Información de la cuenta
- Saldos actuales
- Últimas 20 transacciones
- Acceso: Botón "Imprimir" en formulario de cuenta

### Calendario de Amortización
- Información del préstamo
- Resumen financiero
- Tabla completa de pagos programados
- Acceso: Botón "Imprimir" en formulario de préstamo

## 🔐 Seguridad

### Reglas de Acceso
- Usuarios solo ven sus propias transacciones
- Gerentes y Directores ven todas las transacciones
- Aislamiento automático multi-compañía

### Permisos por Grupo
| Función | Usuario | Gerente | Director |
|---------|---------|---------|----------|
| Ver cuentas | ✅ | ✅ | ✅ |
| Crear cuentas | ✅ | ✅ | ✅ |
| Crear transacciones | ✅ | ✅ | ✅ |
| Aprobar préstamos < $50k | ❌ | ✅ | ✅ |
| Aprobar préstamos > $50k | ❌ | ❌ | ✅ |
| Configurar intereses | ❌ | ✅ | ✅ |

## 🔄 Flujo de Integración Contable

### Depósito
```
Débito: Cuenta Bancaria (Activo)
Crédito: Cuenta Fuente
```

### Retiro
```
Débito: Cuenta Destino
Crédito: Cuenta Bancaria (Activo)
```

### Desembolso de Préstamo
```
Débito: Préstamo por Cobrar (Activo)
Crédito: Cuenta Bancaria (Activo)
```

### Pago de Préstamo
```
Débito: Cuenta Bancaria (Activo)
Crédito: Préstamo por Cobrar (Principal)
Crédito: Ingresos por Intereses (Interés)
```

## 🐛 Solución de Problemas

### La transacción no crea asiento contable
- Verificar que la cuenta tenga diario configurado
- Verificar que las cuentas de débito/crédito estén configuradas
- Verificar que el usuario tenga permisos de contabilidad

### No puedo aprobar préstamos
- Verificar que esté asignado al grupo "Gerente Bancario" o superior

### El interés no se calcula automáticamente
- Verificar que la tarea cron esté activa
- Verificar que la cuenta tenga tasa de interés configurada
- Verificar que hayan pasado al menos 30 días desde el último cálculo

## 📝 Notas Técnicas

### Secuencias
- Transacciones: `TRX/2024/00001`
- Préstamos: `LOAN/2024/00001`
- Pagos: `PMT/2024/00001`

### Campos Calculados
- Saldo de cuenta: Suma de transacciones publicadas
- Saldo disponible: Saldo - retenciones activas
- Pago mensual: Fórmula de amortización estándar

### Validaciones
- Fondos suficientes antes de retiro/transferencia
- Consistencia de compañía en todos los registros relacionados
- Transferencias solo entre cuentas de la misma compañía

## 🤝 Soporte

Para reportar problemas o solicitar nuevas funcionalidades, contactar al equipo de desarrollo.

## 📜 Licencia
LGPL-3 (Por confirmar licencia)
