// NavBar — role-aware navigation.
window.Views.NavBar = {
  computed: { user() { return store.user; } },
  methods: {
    async logout() {
      try { await API.post('/logout'); } catch (e) { /* ignore */ }
      API.clearToken();
      store.user = null;
      this.$router.push('/login');
    },
  },
  template: `
  <nav class="navbar navbar-expand-lg navbar-dark bg-success mb-3">
    <div class="container">
      <router-link class="navbar-brand" to="/"><i class="bi bi-signpost-2"></i> TrekManage</router-link>
      <div class="navbar-nav me-auto" v-if="user">
        <template v-if="user.role==='admin'">
          <router-link class="nav-link" to="/admin">Dashboard</router-link>
          <router-link class="nav-link" to="/admin/treks">Treks</router-link>
          <router-link class="nav-link" to="/admin/staff">Staff</router-link>
          <router-link class="nav-link" to="/admin/users">Users</router-link>
          <router-link class="nav-link" to="/admin/bookings">Bookings</router-link>
        </template>
        <template v-else-if="user.role==='staff'">
          <router-link class="nav-link" to="/staff">Dashboard</router-link>
          <router-link class="nav-link" to="/profile">Profile</router-link>
        </template>
        <template v-else>
          <router-link class="nav-link" to="/trekker">Dashboard</router-link>
          <router-link class="nav-link" to="/treks">Browse Treks</router-link>
          <router-link class="nav-link" to="/bookings">My Bookings</router-link>
          <router-link class="nav-link" to="/history">History</router-link>
          <router-link class="nav-link" to="/profile">Profile</router-link>
        </template>
      </div>
      <span class="navbar-text text-white-50 me-3" v-if="user">{{ user.name }} &middot; {{ user.role }}</span>
      <button v-if="user" class="btn btn-outline-light btn-sm" @click="logout">Logout</button>
    </div>
  </nav>`,
};

// Profile — used by trekkers and staff.
window.Views.Profile = {
  data() { return { name: '', phone: '', new_password: '', experience_years: 0, bio: '', busy: false }; },
  computed: { user() { return store.user; } },
  created() {
    this.name = this.user.name;
    this.phone = this.user.phone || '';
    this.experience_years = this.user.experience_years || 0;
    this.bio = this.user.bio || '';
  },
  methods: {
    async save() {
      this.busy = true;
      try {
        const body = { name: this.name, phone: this.phone };
        if (this.new_password) body.new_password = this.new_password;
        if (this.user.role === 'staff') { body.experience_years = this.experience_years; body.bio = this.bio; }
        const updated = await API.put('/profile', body);
        store.user = updated;
        this.new_password = '';
        setFlash('Profile updated.', 'success');
      } catch (e) { setFlash(apiError(e), 'danger'); } finally { this.busy = false; }
    },
  },
  template: `
  <div class="row justify-content-center"><div class="col-md-7">
    <h4 class="mb-3">My Profile</h4>
    <div class="card shadow-sm"><div class="card-body">
      <form @submit.prevent="save">
        <label class="form-label">Name</label>
        <input v-model="name" class="form-control mb-2" required>
        <label class="form-label">Phone</label>
        <input v-model="phone" class="form-control mb-2">
        <template v-if="user.role==='staff'">
          <label class="form-label">Experience (years)</label>
          <input v-model.number="experience_years" type="number" min="0" class="form-control mb-2">
          <label class="form-label">Bio</label>
          <textarea v-model="bio" class="form-control mb-2" rows="2"></textarea>
        </template>
        <label class="form-label">New password <span class="text-muted small">(leave blank to keep)</span></label>
        <input v-model="new_password" type="password" class="form-control mb-3">
        <button class="btn btn-success" :disabled="busy">Save changes</button>
      </form>
    </div></div>
  </div></div>`,
};
