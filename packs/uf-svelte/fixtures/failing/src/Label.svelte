<script>
  /** @type {{ label: string }} */
  let { label = 42 } = $props();
</script>

<span>{@html label}</span>
