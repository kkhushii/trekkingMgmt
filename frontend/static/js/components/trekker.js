window.Views.TrekkerDashboard = {
  data() { return { stats: null }; },
  async created() { this.stats = await API.get('/stats'); },
  watch: { stats() { this.$nextTick(this.draw); } },
  methods: {
    draw() {
      if (!window.Chart || !this.$refs.chart || !this.stats) return;
      new Chart(this.$refs.chart, {
        type: 'doughnut',
        data: {
          labels: ['Active', 'Completed', 'Cancelled'],
          datasets: [{ data: [this.stats.active, this.stats.completed, this.stats.cancelled],
                       backgroundColor: ['#198754', '#0d6efd', '#dc3545'] }],
        },
        options: { plugins: { legend: { position: 'bottom' } } },
      });
    },
  },
  template: `
  <div v-if="stats">
    <h4 class="mb-3">My Dashboard</h4>
    <div class="row g-3 mb-3">
      <div class="col-6 col-md-3"><div class="card text-center"><div class="card-body"><h3>{{ stats.total_bookings }}</h3><small class="text-muted">Total</small></div></div></div>
      <div class="col-6 col-md-3"><div class="card text-center"><div class="card-body"><h3>{{ stats.active }}</h3><small class="text-muted">Active</small></div></div></div>
      <div class="col-6 col-md-3"><div class="card text-center"><div class="card-body"><h3>{{ stats.completed }}</h3><small class="text-muted">Completed</small></div></div></div>
      <div class="col-6 col-md-3"><div class="card text-center"><div class="card-body"><h3>{{ stats.cancelled }}</h3><small class="text-muted">Cancelled</small></div></div></div>
    </div>
    <div class="card"><div class="card-body" style="max-width:340px;margin:auto"><canvas ref="chart"></canvas></div></div>
  </div>`,
};

window.Views.BrowseTreks = {
  data() { return { treks: [], difficulty: '', location: '', loading: true }; },
  created() { this.load(); },
  methods: {
    async load() {
      this.loading = true;
      const params = { status: 'Open' };
      if (this.difficulty) params.difficulty = this.difficulty;
      if (this.location) params.location = this.location;
      const res = await API.get('/treks', params);
      this.treks = res.treks;
      this.loading = false;
    },
    async book(t) {
      try {
        await API.post('/bookings', { trek_id: t.id });
        setFlash('Booked "' + t.trek_name + '"!', 'success');
        this.load();
      } catch (e) { setFlash(apiError(e), 'danger'); }
    },
  },
  template: `
  <div>
    <h4 class="mb-3">Browse Treks</h4>
    <div class="row g-2 mb-3">
      <div class="col-md-4"><input v-model="location" class="form-control" placeholder="Filter by location"></div>
      <div class="col-md-3"><select v-model="difficulty" class="form-select"><option value="">Any difficulty</option><option>Easy</option><option>Moderate</option><option>Hard</option></select></div>
      <div class="col-md-2"><button class="btn btn-outline-success w-100" @click="load">Filter</button></div>
    </div>
    <p v-if="loading">Loading...</p>
    <p v-else-if="!treks.length" class="text-muted">No open treks match.</p>
    <div class="row g-3">
      <div class="col-md-6 col-lg-4" v-for="t in treks" :key="t.id">
        <div class="card h-100"><div class="card-body">
          <h5 class="card-title">{{ t.trek_name }}</h5>
          <p class="mb-1"><i class="bi bi-geo-alt"></i> {{ t.location }}</p>
          <span class="badge bg-secondary">{{ t.difficulty }}</span>
          <span class="badge bg-info text-dark">{{ t.duration_days }} days</span>
          <span class="badge bg-light text-dark">&#8377;{{ t.price }}</span>
          <p class="mt-2 mb-2 small text-muted">{{ t.available_slots }} / {{ t.total_slots }} slots left</p>
          <button class="btn btn-success btn-sm" :disabled="t.available_slots<=0" @click="book(t)">
            {{ t.available_slots>0 ? 'Book this trek' : 'Full' }}
          </button>
        </div></div>
      </div>
    </div>
  </div>`,
};

window.Views.MyBookings = {
  data() { return { bookings: [], exporting: false }; },
  created() { this.load(); },
  methods: {
    async load() {
      const res = await API.get('/bookings');
      this.bookings = res.bookings.filter((b) => b.status !== 'Completed');
    },
    async cancel(b) {
      try { await API.del('/bookings/' + b.id); setFlash('Booking cancelled.', 'info'); this.load(); }
      catch (e) { setFlash(apiError(e), 'danger'); }
    },
    async exportCsv() {
      this.exporting = true;
      try {
        const res = await API.post('/jobs/export');
        if (res.mode === 'sync') { this.download(res.file); }
        else { await this.poll(res.job_id); }
      } catch (e) { setFlash(apiError(e), 'danger'); } finally { this.exporting = false; }
    },
    async poll(jobId) {
      for (let i = 0; i < 20; i++) {
        const s = await API.get('/jobs/' + jobId);
        if (s.state === 'SUCCESS') { this.download(s.result.file); return; }
        if (s.state === 'FAILURE') { setFlash('Export failed.', 'danger'); return; }
        await new Promise((r) => setTimeout(r, 500));
      }
      setFlash('Export is taking longer than expected.', 'warning');
    },
    async download(file) {
      const resp = await API.http.get('/jobs/download/' + file, { responseType: 'blob' });
      const url = URL.createObjectURL(resp.data);
      const a = document.createElement('a');
      a.href = url; a.download = file; a.click();
      URL.revokeObjectURL(url);
      setFlash('Export downloaded.', 'success');
    },
  },
  template: `
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h4 class="mb-0">My Bookings</h4>
      <button class="btn btn-outline-success btn-sm" @click="exportCsv" :disabled="exporting">
        <i class="bi bi-download"></i> {{ exporting ? 'Exporting...' : 'Export CSV (batch job)' }}
      </button>
    </div>
    <p v-if="!bookings.length" class="text-muted">No active bookings.</p>
    <table v-else class="table table-striped align-middle">
      <thead><tr><th>Trek</th><th>Booked on</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="b in bookings" :key="b.id">
        <td>{{ b.trek_name }}</td>
        <td>{{ (b.booking_date||'').slice(0,10) }}</td>
        <td><span class="badge bg-success">{{ b.status }}</span></td>
        <td><button v-if="b.status==='Booked'" class="btn btn-outline-danger btn-sm" @click="cancel(b)">Cancel</button></td>
      </tr></tbody>
    </table>
  </div>`,
};

window.Views.History = {
  data() { return { bookings: [] }; },
  async created() {
    const res = await API.get('/bookings');
    this.bookings = res.bookings.filter((b) => b.status === 'Completed');
  },
  template: `
  <div>
    <h4 class="mb-3">Trek History</h4>
    <p v-if="!bookings.length" class="text-muted">No completed treks yet.</p>
    <table v-else class="table">
      <thead><tr><th>Trek</th><th>Booked on</th><th>Status</th></tr></thead>
      <tbody><tr v-for="b in bookings" :key="b.id">
        <td>{{ b.trek_name }}</td><td>{{ (b.booking_date||'').slice(0,10) }}</td>
        <td><span class="badge bg-primary">{{ b.status }}</span></td>
      </tr></tbody>
    </table>
  </div>`,
};
