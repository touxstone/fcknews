<script lang="ts">
  let { data } = $props();
  const health = $derived(data.health as { status: string; contract: string; time: string } | null);
</script>

<section>
  <h1>Explorar datos públicos con fuente</h1>
  <p>
    Cada cifra se rastrea a su tabla, serie, unidad y fecha de consulta. Cada consulta se
    puede reproducir y exportar con la atribución de la fuente.
  </p>

  <div class="status" class:ok={health?.status === 'ok'} class:down={!health}>
    {#if health}
      <strong>API en línea.</strong>
      Contrato <code>{health.contract}</code> · consultado {health.time}.
    {:else}
      <strong>API no disponible.</strong>
      La interfaz funciona, pero las consultas requieren conexión con el servidor.
    {/if}
  </div>

  <h2>Qué hay en esta primera entrega</h2>
  <ul>
    <li>Estado y registro de fuentes con licencia CC BY 4.0.</li>
    <li>Contrato de datos compartido entre API e interfaz.</li>
    <li>Base para el explorador, la tabla y las visualizaciones (PR 4).</li>
  </ul>

  <p class="muted">
    Los datos del INE se publican bajo CC BY 4.0. El INE no avala ni es responsable del
    análisis derivado.
  </p>
</section>

<style>
  h1 { font-size: 1.6rem; margin-top: 0; }
  .status {
    border: 1px solid #e5e5e5;
    border-left: 4px solid #b00020;
    background: #fff;
    padding: 0.9rem 1rem;
    margin: 1.25rem 0;
  }
  .status.ok { border-left-color: #1b7f3a; }
  .muted { color: #666; font-size: 0.9rem; }
  code { background: #f1f1f1; padding: 0.1rem 0.3rem; border-radius: 3px; }
</style>
