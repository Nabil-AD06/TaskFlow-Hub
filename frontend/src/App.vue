<script setup>
import { ref, computed, onMounted } from 'vue'

const API = '/api/tasks'
const tasks = ref([])
const newTitle = ref('')
const error = ref('')
const editingId = ref(null)
const editTitle = ref('')

const remaining = computed(() => tasks.value.filter((t) => !t.done).length)

async function request(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) throw new Error(`Erreur ${res.status}`)
  return res.status === 204 ? null : res.json()
}

// Exécute une action puis recharge la liste ; affiche l'erreur éventuelle.
async function act(fn) {
  try {
    await fn()
    tasks.value = await request(API)
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}

const load = () => act(async () => {})

const add = () =>
  act(async () => {
    const title = newTitle.value.trim()
    if (!title) return
    await request(API, { method: 'POST', body: JSON.stringify({ title }) })
    newTitle.value = ''
  })

const toggle = (t) =>
  act(() => request(`${API}/${t.id}`, { method: 'PUT', body: JSON.stringify({ done: !t.done }) }))

function startEdit(t) {
  editingId.value = t.id
  editTitle.value = t.title
}

const saveEdit = (t) =>
  act(async () => {
    await request(`${API}/${t.id}`, { method: 'PUT', body: JSON.stringify({ title: editTitle.value }) })
    editingId.value = null
  })

const remove = (t) => act(() => request(`${API}/${t.id}`, { method: 'DELETE' }))

onMounted(load)
</script>

<template>
  <main class="card">
    <h1>TaskFlow</h1>
    <p class="sub">{{ remaining }} tâche(s) restante(s) sur {{ tasks.length }}</p>

    <p v-if="error" class="error">{{ error }}</p>

    <div class="add">
      <input v-model="newTitle" placeholder="Nouvelle tâche…" maxlength="200" @keyup.enter="add" />
      <button @click="add">Ajouter</button>
    </div>

    <ul>
      <li v-for="t in tasks" :key="t.id" :class="{ done: t.done }">
        <input type="checkbox" :checked="t.done" @change="toggle(t)" />
        <template v-if="editingId === t.id">
          <input v-model="editTitle" class="edit" @keyup.enter="saveEdit(t)" @keyup.esc="editingId = null" />
          <button @click="saveEdit(t)">OK</button>
        </template>
        <template v-else>
          <span class="title">{{ t.title }}</span>
          <button class="ghost" @click="startEdit(t)">Modifier</button>
          <button class="ghost danger" @click="remove(t)">Supprimer</button>
        </template>
      </li>
    </ul>
    <p v-if="!tasks.length" class="sub">Aucune tâche pour le moment.</p>
  </main>
</template>

<style>
body { margin: 0; background: #f3f4f6; font-family: system-ui, sans-serif; color: #111827; }
.card { max-width: 560px; margin: 48px auto; background: #fff; padding: 28px; border-radius: 14px; box-shadow: 0 4px 20px rgba(0,0,0,.08); }
h1 { margin: 0; }
.sub { color: #6b7280; margin: 4px 0 16px; }
.error { background: #fee2e2; color: #991b1b; padding: 8px 12px; border-radius: 8px; }
.add { display: flex; gap: 8px; margin-bottom: 16px; }
input:not([type=checkbox]) { flex: 1; padding: 10px 12px; border: 1px solid #d1d5db; border-radius: 8px; font-size: 15px; }
button { padding: 9px 14px; border: 0; border-radius: 8px; background: #4f46e5; color: #fff; cursor: pointer; font-size: 14px; }
button.ghost { background: transparent; color: #4f46e5; padding: 6px 8px; }
button.danger { color: #dc2626; }
ul { list-style: none; padding: 0; margin: 0; }
li { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid #f3f4f6; }
.title { flex: 1; }
.done .title { text-decoration: line-through; color: #9ca3af; }
</style>
