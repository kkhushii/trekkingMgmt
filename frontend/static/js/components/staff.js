window.Views.StaffDashboard = {
  data() { return { treks: [], loading: true }; },
  created() { this.load(); },
  methods: {
    async load() {
      this.loading = true;
      const res = await API.get('/my-treks');
      this.treks = res.treks;
      this.loading = false;
    },
    async update(t) {
      try {
        await API.put('/my-treks/' + t.id, { available_slots: t.available_slots, status: t.status });
        setFlash('Trek "' + t.trek_name + '" updated.', 'success');
        this.load();
      } catch (e) { setFlash(apiError(e), 'danger'); }
    },
  },
  template: `
  <div>
    <h4 class="mb-3">My Assigned Treks</h4>
    <p v-if="loading">Loading...</p>
    <p v-else-if="!treks.length" class="text-muted">You have no assigned treks yet.</p>
    <div class="row g-3">
      <div class="col-md-6" v-for="t in treks" :key="t.id">
        <div class="card"><div class="card-body">
          <h5 class="card-title">{{ t.trek_name }} <small class="text-muted">#{{ t.id }}</small></h5>
          <p class="mb-1"><i class="bi bi-geo-alt"></i> {{ t.location }} &middot; {{ t.difficulty }}</p>
          <p class="small text-muted">Booked: {{ t.booked_count }} / {{ t.total_slots }}</p>
          <div class="row g-2 align-items-end">
            <div class="col-5">
              <label class="form-label small mb-0">Available slots</label>
              <input v-model.number="t.available_slots" type="number" min="0" class="form-control form-control-sm">
            </div>
            <div class="col-5">
              <label class="form-label small mb-0">Status</label>
              <select v-model="t.status" class="form-select form-select-sm">
                <option>Open</option><option>Ongoing</option><option>Closed</option><option>Completed</option>
              </select>
            </div>
            <div class="col-2"><button class="btn btn-success btn-sm w-100" @click="update(t)">Save</button></div>
          </div>
        </div></div>
      </div>
    </div>
  </div>`,
};
