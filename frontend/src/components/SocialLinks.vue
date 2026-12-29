<script setup>
import { computed } from 'vue'

import { useCatalogStore } from '@/stores/catalog'

const props = defineProps({
  variant: { type: String, default: 'compact' }, // 'compact' | 'pills'
  title: { type: String, default: '' },
})

const catalogStore = useCatalogStore()

const links = computed(() => catalogStore.storeSettings)
const hasAnyLink = computed(() =>
  Boolean(links.value.instagram_url || links.value.tiktok_url || links.value.whatsapp_url),
)
</script>

<template>
  <div v-if="hasAnyLink" :class="variant === 'pills' ? 'space-y-2' : 'inline-flex items-center gap-2'">
    <div v-if="title && variant === 'pills'" class="text-xs font-medium text-stone-500 dark:text-stone-400">
      {{ title }}
    </div>

    <div class="flex flex-wrap items-center gap-2">
      <!-- WhatsApp -->
      <a
        v-if="links.whatsapp_url"
        :href="links.whatsapp_url"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="WhatsApp"
        title="Написать в WhatsApp"
        class="inline-flex items-center justify-center gap-2 rounded-xl border border-emerald-200 dark:border-emerald-900/70 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 dark:hover:bg-emerald-900/60 transition-colors active:scale-95"
        :class="variant === 'pills' ? 'h-10 px-3.5 text-xs font-semibold' : 'w-10 h-10'"
      >
        <svg class="w-5 h-5 shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path
            d="M20.52 3.48A11.86 11.86 0 0 0 12.06 0C5.5 0 .16 5.34.16 11.9c0 2.1.55 4.15 1.6 5.96L0 24l6.33-1.66a11.85 11.85 0 0 0 5.73 1.46h.01c6.56 0 11.9-5.34 11.9-11.9 0-3.18-1.24-6.17-3.45-8.42Zm-8.45 18.3h-.01a9.86 9.86 0 0 1-5.03-1.38l-.36-.21-3.76.99 1-3.66-.24-.38a9.84 9.84 0 0 1-1.51-5.24c0-5.44 4.43-9.87 9.88-9.87 2.64 0 5.12 1.03 6.98 2.9a9.81 9.81 0 0 1 2.9 6.98c0 5.45-4.43 9.87-9.85 9.87Zm5.41-7.4c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.64.08-.3-.15-1.26-.46-2.4-1.48-.88-.79-1.48-1.76-1.65-2.06-.17-.3-.02-.46.13-.6.13-.14.3-.35.44-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.61-.92-2.2-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48s1.07 2.88 1.22 3.08c.15.2 2.1 3.21 5.09 4.5.71.31 1.27.49 1.7.63.71.23 1.36.2 1.88.12.57-.09 1.76-.72 2.01-1.41.25-.7.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35Z"
          />
        </svg>
        <span v-if="variant === 'pills'">WhatsApp</span>
      </a>

      <!-- Instagram -->
      <a
        v-if="links.instagram_url"
        :href="links.instagram_url"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Instagram"
        title="Наш Instagram"
        class="inline-flex items-center justify-center gap-2 rounded-xl border border-pink-200 dark:border-pink-900/70 bg-pink-50 dark:bg-pink-950/35 text-pink-700 dark:text-pink-300 hover:bg-pink-100 dark:hover:bg-pink-900/55 transition-colors active:scale-95"
        :class="variant === 'pills' ? 'h-10 px-3.5 text-xs font-semibold' : 'w-10 h-10'"
      >
        <svg class="w-5 h-5 shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path
            d="M12 2.16c3.2 0 3.58.01 4.85.07 1.17.05 1.8.25 2.23.41.56.22.96.48 1.38.9.42.42.68.82.9 1.38.16.43.36 1.06.41 2.23.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.05 1.17-.25 1.8-.41 2.23-.22.56-.48.96-.9 1.38-.42.42-.82.68-1.38.9-.43.16-1.06.36-2.23.41-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-1.17-.05-1.8-.25-2.23-.41a3.7 3.7 0 0 1-1.38-.9 3.7 3.7 0 0 1-.9-1.38c-.16-.43-.36-1.06-.41-2.23C2.17 15.58 2.16 15.2 2.16 12s.01-3.58.07-4.85c.05-1.17.25-1.8.41-2.23.22-.56.48-.96.9-1.38.42-.42.82-.68 1.38-.9.43-.16 1.06-.36 2.23-.41C8.42 2.17 8.8 2.16 12 2.16ZM12 0C8.74 0 8.33.01 7.05.07 5.78.13 4.9.33 4.14.63a5.88 5.88 0 0 0-2.12 1.39A5.88 5.88 0 0 0 .63 4.14C.33 4.9.13 5.78.07 7.05.01 8.33 0 8.74 0 12s.01 3.67.07 4.95c.06 1.27.26 2.15.56 2.91.31.8.72 1.47 1.39 2.12.65.67 1.32 1.08 2.12 1.39.76.3 1.64.5 2.91.56C8.33 23.99 8.74 24 12 24s3.67-.01 4.95-.07c1.27-.06 2.15-.26 2.91-.56a5.88 5.88 0 0 0 2.12-1.39 5.88 5.88 0 0 0 1.39-2.12c.3-.76.5-1.64.56-2.91.06-1.28.07-1.69.07-4.95s-.01-3.67-.07-4.95c-.06-1.27-.26-2.15-.56-2.91a5.88 5.88 0 0 0-1.39-2.12A5.88 5.88 0 0 0 19.86.63C19.1.33 18.22.13 16.95.07 15.67.01 15.26 0 12 0Zm0 5.84A6.16 6.16 0 1 0 18.16 12 6.16 6.16 0 0 0 12 5.84ZM12 16a4 4 0 1 1 4-4 4 4 0 0 1-4 4Zm6.41-11.85a1.44 1.44 0 1 0 1.44 1.44 1.44 1.44 0 0 0-1.44-1.44Z"
          />
        </svg>
        <span v-if="variant === 'pills'">Instagram</span>
      </a>

      <!-- TikTok -->
      <a
        v-if="links.tiktok_url"
        :href="links.tiktok_url"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="TikTok"
        title="Наш TikTok"
        class="inline-flex items-center justify-center gap-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-stone-100 dark:bg-stone-800 text-stone-900 dark:text-stone-100 hover:bg-stone-200 dark:hover:bg-stone-700 transition-colors active:scale-95"
        :class="variant === 'pills' ? 'h-10 px-3.5 text-xs font-semibold' : 'w-10 h-10'"
      >
        <svg class="w-5 h-5 shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path
            d="M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-5.2 1.74 2.89 2.89 0 0 1 2.31-4.64 2.93 2.93 0 0 1 .88.13V9.4a6.84 6.84 0 0 0-1-.05A6.33 6.33 0 0 0 5 20.1a6.34 6.34 0 0 0 10.86-4.43v-7a8.16 8.16 0 0 0 4.77 1.52v-3.4a4.85 4.85 0 0 1-1.04-.1Z"
          />
        </svg>
        <span v-if="variant === 'pills'">TikTok</span>
      </a>
    </div>
  </div>
</template>
