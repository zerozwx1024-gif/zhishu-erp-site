export default [
  {
    path: '/organization/structure',
    name: 'organization-structure',
    component: () => import('./views/OrganizationView.vue'),
    meta: { title: '组织架构', description: '维护集团、公司等组织层级，部门与用户都归属到具体组织。', permission: 'organization.view', requiresOrganizationManagement: true },
  },
  {
    path: '/organization/departments',
    name: 'organization-departments',
    component: () => import('./views/DepartmentView.vue'),
    meta: { title: '部门管理', description: '按组织维护部门层级，支持设置负责人和部门人数统计。', permission: 'department.view', requiresOrganizationManagement: true },
  },
  {
    path: '/organization/accounts',
    name: 'organization-accounts',
    component: () => import('./views/AccountView.vue'),
    meta: { title: '账号管理', description: '账号是系统登录身份，一个账号绑定一个用户，并可以分配多个角色。', permission: 'account.view', requiresOrganizationManagement: true },
  },
  {
    path: '/organization/users',
    name: 'organization-users',
    component: () => import('./views/UserView.vue'),
    meta: { title: '用户管理', description: '维护员工档案。用户是业务人员，登录账号在账号管理中单独维护。', permission: 'user.view', requiresOrganizationManagement: true },
  },
  {
    path: '/organization/roles',
    name: 'organization-roles',
    component: () => import('./views/RoleView.vue'),
    meta: { title: '角色管理', description: '维护系统角色，账号通过角色获得对应的菜单与操作权限。', permission: 'role.view', requiresOrganizationManagement: true },
  },
]
