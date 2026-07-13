function redirectByRole(router, user) {
  if (user.role === 'admin') router.push('/admin');
  else if (user.role === 'staff') router.push('/staff');
  else router.push('/trekker');
}
window.redirectByRole = redirectByRole;

function homeFor(user) {
  return user.role === 'admin' ? '/admin' : user.role === 'staff' ? '/staff' : '/trekker';
}

const routes = [
  { path: '/login', component: Views.Login, meta: { public: true } },
  { path: '/register', component: Views.Register, meta: { public: true } },
  { path: '/trekker', component: Views.TrekkerDashboard, meta: { roles: ['trekker'] } },
  { path: '/treks', component: Views.BrowseTreks, meta: { roles: ['trekker'] } },
  { path: '/bookings', component: Views.MyBookings, meta: { roles: ['trekker'] } },
  { path: '/history', component: Views.History, meta: { roles: ['trekker'] } },
  { path: '/staff', component: Views.StaffDashboard, meta: { roles: ['staff'] } },
  { path: '/profile', component: Views.Profile, meta: { roles: ['trekker', 'staff'] } },
  { path: '/admin', component: Views.AdminDashboard, meta: { roles: ['admin'] } },
  { path: '/admin/treks', component: Views.AdminTreks, meta: { roles: ['admin'] } },
  { path: '/admin/staff', component: Views.AdminStaff, meta: { roles: ['admin'] } },
  { path: '/admin/users', component: Views.AdminUsers, meta: { roles: ['admin'] } },
  { path: '/admin/bookings', component: Views.AdminBookings, meta: { roles: ['admin'] } },
  { path: '/', redirect: () => (store.user ? homeFor(store.user) : '/login') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
];

const router = VueRouter.createRouter({ history: VueRouter.createWebHashHistory(), routes });

router.beforeEach((to) => {
  if (to.meta.public) return store.user ? homeFor(store.user) : true;
  if (!store.user) return '/login';
  if (to.meta.roles && !to.meta.roles.includes(store.user.role)) return homeFor(store.user);
  return true;
});

const App = {
  computed: { flash() { return flash; } },
  template: `
    <nav-bar></nav-bar>
    <div class="container pb-5">
      <div v-if="flash.text" :class="'alert alert-' + flash.kind" role="alert">{{ flash.text }}</div>
      <router-view></router-view>
    </div>`,
};

async function boot() {
  if (API.getToken()) {
    try { store.user = await API.get('/me'); }
    catch (e) { API.clearToken(); }
  }
  const app = Vue.createApp(App);
  app.component('nav-bar', Views.NavBar);
  app.use(router);
  app.mount('#app');
}
boot();
