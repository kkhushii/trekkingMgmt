window.Views.AdminDashboard = {
  data() { return { stats: null }; },
  async created() { this.stats = await API.get('/stats'); },
  watch: { stats() { this.$nextTick(this.draw); } },
  methods: {
    draw() {
      if (!window.Chart || !this.stats) return;
      const donut = (ref, obj, colors) => {
        if (!ref) return;
        new Chart(ref, {
          type: 'doughnut',
          data: { labels: Object.keys(obj), datasets: [{ data: Object.values(obj), backgroundColor: colors }] },
          options: { plugins: { legend: { position: 'bottom' } } },
        });
      };
      const palette = ['#198754', '#0d6efd', '#ffc107', '#dc3545', '#6c757d', '#20c997'];
      donut(this.$refs.trekChart, this.stats.treks_by_status, palette);
      donut(this.$refs.bookChart, this.stats.bookings_by_status, palette);
    },
  },
  template: `
  <div v-if="stats">
    <h4 class="mb-3">Admin Dashboard</h4>
    <div class="row g-3 mb-4">
      <div class="col-6 col-md"><div class="card text-center"><div class="card-body"><h3>{{ stats.total_treks }}</h3><small class="text-muted">Treks</small></div></div></div>
      <div class="col-6 col-md"><div class="card text-center"><div class="card-body"><h3>{{ stats.total_bookings }}</h3><small class="text-muted">Bookings</small></div></div></div>
      <div class="col-6 col-md"><div class="card text-center"><div class="card-body"><h3>{{ stats.total_users }}</h3><small class="text-muted">Trekkers</small></div></div></div>
      <div class="col-6 col-md"><div class="card text-center"><div class="card-body"><h3>{{ stats.total_staff }}</h3><small class="text-muted">Staff</small></div></div></div>
      <div class="col-6 col-md"><div class="card text-center"><div class="card-body"><h3 class="text-warning">{{ stats.pending_staff }}</h3><small class="text-muted">Pending staff</small></div></div></div>
    </div>
    <div class="row g-3">
      <div class="col-md-6"><div class="card"><div class="card-body"><h6 class="text-center">Treks by status</h6><div style="max-width:300px;margin:auto"><canvas ref="trekChart"></canvas></div></div></div></div>
      <div class="col-md-6"><div class="card"><div class="card-body"><h6 class="text-center">Bookings by status</h6><div style="max-width:300px;margin:auto"><canvas ref="bookChart"></canvas></div></div></div></div>
    </div>
  </div>`,
};

const BLANK_TREK = () => ({
  id: null, trek_name: '', location: '', difficulty: 'Easy', duration_days: 1,
  total_slots: 10, available_slots: 10, start_date: '', end_date: '', price: 0,
  assigned_staff_id: '', status: 'Pending', description: '',
});

window.Views.AdminTreks = {
  data() { return { treks: [], staff: [], form: null }; },
  created() { this.load(); },
  methods: {
    async load() {
      const [tr, st] = [await API.get('/treks'), await API.get('/staff')];
      this.treks = tr.treks;
      this.staff = st.staff.filter((s) => s.approval_status === 'approved');
    },
    newTrek() { this.form = BLANK_TREK(); },
    edit(t) { this.form = Object.assign(BLANK_TREK(), t, { assigned_staff_id: t.assigned_staff_id || '' }); },
    cancel() { this.form = null; },
    async save() {
      try {
        const body = Object.assign({}, this.form);
        if (this.form.id) await API.put('/treks/' + this.form.id, body);
        else await API.post('/treks', body);
        setFlash('Trek saved.', 'success');
        this.form = null; this.load();
      } catch (e) { setFlash(apiError(e), 'danger'); }
    },
    async remove(t) {
      if (!confirm('Delete "' + t.trek_name + '"?')) return;
      try { await API.del('/treks/' + t.id); setFlash('Trek deleted.', 'info'); this.load(); }
      catch (e) { setFlash(apiError(e), 'danger'); }
    },
  },
  template: `
  <div>
    <div class="d-flex justify-content-between mb-3">
      <h4 class="mb-0">Manage Treks</h4>
      <button class="btn btn-success btn-sm" @click="newTrek"><i class="bi bi-plus"></i> New trek</button>
    </div>

    <div v-if="form" class="card mb-3 border-success"><div class="card-body">
      <h6>{{ form.id ? 'Edit trek' : 'New trek' }}</h6>
      <div class="row g-2">
        <div class="col-md-6"><input v-model="form.trek_name" class="form-control" placeholder="Trek name"></div>
        <div class="col-md-6"><input v-model="form.location" class="form-control" placeholder="Location"></div>
        <div class="col-md-3"><select v-model="form.difficulty" class="form-select"><option>Easy</option><option>Moderate</option><option>Hard</option></select></div>
        <div class="col-md-3"><input v-model.number="form.duration_days" type="number" min="1" class="form-control" placeholder="Days"></div>
        <div class="col-md-3"><input v-model.number="form.total_slots" type="number" min="1" class="form-control" placeholder="Total slots"></div>
        <div class="col-md-3"><input v-model.number="form.price" type="number" min="0" class="form-control" placeholder="Price"></div>
        <div class="col-md-3"><input v-model="form.start_date" type="date" class="form-control"></div>
        <div class="col-md-3"><input v-model="form.end_date" type="date" class="form-control"></div>
        <div class="col-md-3"><select v-model="form.assigned_staff_id" class="form-select"><option value="">Unassigned</option><option v-for="s in staff" :value="s.id">{{ s.name }}</option></select></div>
        <div class="col-md-3" v-if="form.id"><select v-model="form.status" class="form-select"><option>Pending</option><option>Approved</option><option>Open</option><option>Ongoing</option><option>Closed</option><option>Completed</option></select></div>
        <div class="col-12"><input v-model="form.description" class="form-control" placeholder="Description"></div>
      </div>
      <div class="mt-2">
        <button class="btn btn-success btn-sm" @click="save">Save</button>
        <button class="btn btn-outline-secondary btn-sm" @click="cancel">Cancel</button>
      </div>
    </div></div>

    <table class="table table-striped align-middle">
      <thead><tr><th>Trek</th><th>Location</th><th>Diff.</th><th>Status</th><th>Slots</th><th>Staff</th><th></th></tr></thead>
      <tbody><tr v-for="t in treks" :key="t.id">
        <td>{{ t.trek_name }}</td><td>{{ t.location }}</td><td>{{ t.difficulty }}</td>
        <td><span class="badge bg-secondary">{{ t.status }}</span></td>
        <td>{{ t.available_slots }}/{{ t.total_slots }}</td>
        <td>{{ t.assigned_staff_name || '-' }}</td>
        <td class="text-nowrap">
          <button class="btn btn-outline-primary btn-sm" @click="edit(t)">Edit</button>
          <button class="btn btn-outline-danger btn-sm" @click="remove(t)">Delete</button>
        </td>
      </tr></tbody>
    </table>
  </div>`,
};

window.Views.AdminStaff = {
  data() { return { staff: [] }; },
  created() { this.load(); },
  methods: {
    async load() { this.staff = (await API.get('/staff')).staff; },
    async act(u, action) {
      try { await API.post('/staff/' + u.id + '/' + action); setFlash('Done.', 'success'); this.load(); }
      catch (e) { setFlash(apiError(e), 'danger'); }
    },
  },
  template: `
  <div>
    <h4 class="mb-3">Manage Staff</h4>
    <table class="table table-striped align-middle">
      <thead><tr><th>Name</th><th>Email</th><th>Approval</th><th></th></tr></thead>
      <tbody><tr v-for="u in staff" :key="u.id">
        <td>{{ u.name }}</td><td>{{ u.email }}</td>
        <td><span class="badge" :class="{'bg-success':u.approval_status==='approved','bg-warning text-dark':u.approval_status==='pending','bg-secondary':u.approval_status==='rejected','bg-dark':u.approval_status==='blacklisted'}">{{ u.approval_status }}</span></td>
        <td class="text-nowrap">
          <button v-if="u.approval_status==='pending'" class="btn btn-outline-success btn-sm" @click="act(u,'approve')">Approve</button>
          <button v-if="u.approval_status==='pending'" class="btn btn-outline-secondary btn-sm" @click="act(u,'reject')">Reject</button>
          <button v-if="u.approval_status!=='blacklisted'" class="btn btn-outline-danger btn-sm" @click="act(u,'blacklist')">Blacklist</button>
        </td>
      </tr></tbody>
    </table>
  </div>`,
};

window.Views.AdminUsers = {
  data() { return { users: [] }; },
  created() { this.load(); },
  methods: {
    async load() { this.users = (await API.get('/users', { role: 'trekker' })).users; },
    async act(u, action) {
      try { await API.post('/users/' + u.id + '/' + action); setFlash('Done.', 'success'); this.load(); }
      catch (e) { setFlash(apiError(e), 'danger'); }
    },
  },
  template: `
  <div>
    <h4 class="mb-3">Manage Users</h4>
    <table class="table table-striped align-middle">
      <thead><tr><th>Name</th><th>Email</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="u in users" :key="u.id">
        <td>{{ u.name }}</td><td>{{ u.email }}</td>
        <td><span class="badge" :class="u.status==='active' ? 'bg-success' : 'bg-dark'">{{ u.status }}</span></td>
        <td>
          <button v-if="u.status==='active'" class="btn btn-outline-danger btn-sm" @click="act(u,'blacklist')">Blacklist</button>
          <button v-else class="btn btn-outline-success btn-sm" @click="act(u,'activate')">Reactivate</button>
        </td>
      </tr></tbody>
    </table>
  </div>`,
};

window.Views.AdminBookings = {
  data() { return { bookings: [] }; },
  async created() { this.bookings = (await API.get('/bookings')).bookings; },
  template: `
  <div>
    <h4 class="mb-3">All Bookings</h4>
    <table class="table table-striped">
      <thead><tr><th>#</th><th>Trek</th><th>Trekker</th><th>Date</th><th>Status</th></tr></thead>
      <tbody><tr v-for="b in bookings" :key="b.id">
        <td>{{ b.id }}</td><td>{{ b.trek_name }}</td><td>{{ b.user_name }}</td>
        <td>{{ (b.booking_date||'').slice(0,10) }}</td><td>{{ b.status }}</td>
      </tr></tbody>
    </table>
  </div>`,
};
