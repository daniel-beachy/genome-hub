<script lang="ts">
  // A small line icon, sized by the text around it. Decorative unless `label` is given.
  import { ICONS, type IconName } from '../lib/icons';
  let { name, label = '', size = '1.15em' }: { name: IconName; label?: string; size?: string } = $props();
</script>

<svg class="icon-svg" viewBox="0 0 24 24" style:width={size} style:height={size} role={label ? 'img' : undefined}
  aria-label={label || undefined} aria-hidden={label ? undefined : 'true'}>{@html ICONS[name]}</svg>

<style>
  svg { flex: none; display: inline-block; vertical-align: -0.2em; fill: none; stroke: currentColor; stroke-width: 1.75;
    stroke-linecap: round; stroke-linejoin: round; }
</style>
