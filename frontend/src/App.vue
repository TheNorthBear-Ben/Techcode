<template>
  <router-view />
</template>

<script setup>
// Vue Router handles all navigation
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

#app {
  font-family: 'JetBrains Mono', 'Space Grotesk', 'Noto Sans', monospace;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: #1A1A1A;
  background: #0D0D0D;
}

/* Custom scrollbar */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
::-webkit-scrollbar-track {
  background: #1A1A1A;
}
::-webkit-scrollbar-thumb {
  background: #FFC107;
  border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
  background: #FFD700;
}

button {
  font-family: inherit;
}

/* Honeycomb background pattern utility */
.hex-bg {
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='100'%3E%3Cpath d='M28 66L0 50V16L28 0l28 16v34L28 66zm0-4L4 48V18L28 4l24 14v30L28 62z' fill='%23FFC10710'/%3E%3C/svg%3E");
}
</style>
