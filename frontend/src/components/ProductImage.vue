<script setup>
import { ref, watch } from 'vue'
import { ShoppingBag } from 'lucide-vue-next'

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: 'MEDINA MODA' },
  imgClass: { type: String, default: 'w-full h-full object-cover' },
})

const hasError = ref(false)

watch(
  () => props.src,
  () => {
    hasError.value = false
  },
)
</script>

<template>
  <div class="relative w-full h-full overflow-hidden bg-stone-100 dark:bg-stone-800/80">
    <img
      v-if="src && !hasError"
      :src="src"
      :alt="alt"
      :class="imgClass"
      loading="lazy"
      @error="hasError = true"
    />
    <div
      v-else
      class="w-full h-full flex flex-col items-center justify-center gap-2 text-stone-400 dark:text-stone-500 p-4 select-none"
    >
      <div class="w-12 h-12 rounded-full bg-stone-200/70 dark:bg-stone-700/60 flex items-center justify-center">
        <ShoppingBag class="w-6 h-6" />
      </div>
      <span class="text-xs font-serif tracking-widest uppercase">MEDINA MODA</span>
    </div>
  </div>
</template>
