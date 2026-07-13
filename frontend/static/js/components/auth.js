window.Views.Login = {
  data() { return { email: '', password: '', err: '', busy: false }; },
  methods: {
    async submit() {
      this.busy = true; this.err = '';
      try {
        const res = await API.post('/login', { email: this.email, password: this.password });
        API.setToken(res.token);
        store.user = res.user;
        redirectByRole(this.$router, res.user);
      } catch (e) { this.err = apiError(e); } finally { this.busy = false; }
    },
  },
  template: `
  <div class="row justify-content-center"><div class="col-md-5">
    <div class="card shadow-sm mt-4"><div class="card-body">
      <h4 class="mb-3">Login</h4>
      <form @submit.prevent="submit">
        <input v-model="email" type="email" class="form-control mb-2" placeholder="Email" required>
        <input v-model="password" type="password" class="form-control mb-3" placeholder="Password" required>
        <button class="btn btn-success w-100" :disabled="busy">{{ busy ? 'Signing in...' : 'Login' }}</button>
      </form>
      <p class="text-danger mt-2 mb-0" v-if="err">{{ err }}</p>
      <p class="mt-3 mb-0 small">No account? <router-link to="/register">Register</router-link></p>
      <hr>
      <p class="small text-muted mb-0">admin@trek.com / admin123<br>staff1@trek.com / staff123<br>trekker1@test.com / trek123</p>
    </div></div>
  </div></div>`,
};

window.Views.Register = {
  data() { return { name: '', email: '', phone: '', password: '', role: 'trekker', msg: '', err: '', busy: false }; },
  methods: {
    async submit() {
      this.busy = true; this.err = ''; this.msg = '';
      try {
        const res = await API.post('/register', {
          name: this.name, email: this.email, phone: this.phone,
          password: this.password, role: this.role,
        });
        this.msg = res.message;
      } catch (e) { this.err = apiError(e); } finally { this.busy = false; }
    },
  },
  template: `
  <div class="row justify-content-center"><div class="col-md-6">
    <div class="card shadow-sm mt-4"><div class="card-body">
      <h4 class="mb-3">Register</h4>
      <div class="alert alert-success" v-if="msg">{{ msg }} <router-link to="/login">Login</router-link></div>
      <form @submit.prevent="submit" v-if="!msg">
        <input v-model="name" class="form-control mb-2" placeholder="Full name" required>
        <input v-model="email" type="email" class="form-control mb-2" placeholder="Email" required>
        <input v-model="phone" class="form-control mb-2" placeholder="Phone">
        <input v-model="password" type="password" class="form-control mb-2" placeholder="Password" minlength="6" required>
        <select v-model="role" class="form-select mb-3">
          <option value="trekker">Register as Trekker</option>
          <option value="staff">Register as Trek Staff (needs admin approval)</option>
        </select>
        <button class="btn btn-success w-100" :disabled="busy">Register</button>
      </form>
      <p class="text-danger mt-2 mb-0" v-if="err">{{ err }}</p>
      <p class="mt-3 mb-0 small">Have an account? <router-link to="/login">Login</router-link></p>
    </div></div>
  </div></div>`,
};
