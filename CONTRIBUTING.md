# Contribuir

Gracias por el interés. Este proyecto es software libre bajo **AGPL-3.0-or-later** y usa el
**Developer Certificate of Origin (DCO) 1.1**: cada commit debe llevar `Signed-off-by` con el
nombre y correo de quien lo authorship.

## Flujo

1. Abre un *issue* antes de un cambio grande.
2. Haz *fork* y crea una rama descriptiva (`feat/…`, `fix/…`, `docs/…`).
3. Ejecuta `pnpm install`, `pnpm -r build`, `pnpm -r typecheck` y `pnpm -r test`.
4. Firma el commit: `git commit -s -m "…"`.
5. Abre un PR contra `main`; los checks de CI deben pasar.

## Reglas

- No incluyas secretos ni claves en el código, tests o capturas.
- Los cambios de contrato (`packages/contract`) requieren actualizar los golden files y los
  criterios de aceptación del [contrato](contrato-de-arranque-v0.md).
- Los datos del INE son CC BY 4.0: mantén la atribución en cualquier ejemplo o *fixture*.
- Respeta el [código de conducta](CODE_OF_CONDUCT.md) (Contributor Covenant 2.1).

## DCO

Al firmar (`-s`) declaras que tienes derecho a enviar el cambio bajo la licencia del proyecto.
El texto completo está en <https://developercertificate.org/>.
