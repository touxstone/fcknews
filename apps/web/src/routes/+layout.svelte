<script lang="ts">
  let { children } = $props();
</script>

<header class="top">
  <a href="/">fcknews</a>
  <span>datos públicos con fuente y cita</span>
</header>
<main>
  {@render children()}
</main>
<footer>
  Fuente de datos: INE · CC BY 4.0 · El INE no avala el análisis derivado.
</footer>

<style>
  :global(body) {
    margin: 0;
    font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
    color: #1a1a1a;
    background: #fafafa;
  }
  :global(a) { color: #0b5fff; }
  .top {
    display: flex;
    gap: 0.75rem;
    align-items: baseline;
    padding: 1rem 1.5rem;
    border-bottom: 1px solid #e5e5e5;
    background: #fff;
  }
  .top a { font-weight: 700; text-decoration: none; font-size: 1.1rem; }
  .top span { color: #666; font-size: 0.9rem; }
  main { max-width: 60rem; margin: 0 auto; padding: 2rem 1.5rem 4rem; }
  footer {
    border-top: 1px solid #e5e5e5;
    padding: 1.25rem 1.5rem;
    color: #666;
    font-size: 0.85rem;
  }
</style>
