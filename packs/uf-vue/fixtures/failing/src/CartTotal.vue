<script setup lang="ts">
import { price } from "./price";

const total: string = price(4);
</script>

<template>
  <p v-for="item in missing">{{total}}</p>
</template>
