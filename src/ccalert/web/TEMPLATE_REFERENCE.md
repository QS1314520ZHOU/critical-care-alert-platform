# Page Template Reference for CCERRP Frontend Pages

## Sidebar Navigation Structure (consistent across all pages)
```html
<aside class="cc-sidebar">
  <div class="cc-sidebar-logo">
    <div class="logo-icon">🏥</div>
    <div>
      <div class="logo-text">CCERRP</div>
      <div class="logo-sub">重症监护平台</div>
    </div>
  </div>
  <nav class="cc-sidebar-nav">
    <div class="cc-nav-group-label">临床业务</div>
    <a href="/workbench" class="cc-nav-item"><span class="nav-icon">📊</span><span class="nav-label">工作台</span></a>
    <a href="/patient-monitor" class="cc-nav-item"><span class="nav-icon">👤</span><span class="nav-label">患者列表</span></a>
    <div class="cc-nav-group-label">风险监测</div>
    <a href="/monitoring-dashboard" class="cc-nav-item"><span class="nav-icon">📈</span><span class="nav-label">监测大屏</span></a>
    <a href="/clinical-task-center" class="cc-nav-item"><span class="nav-icon">📋</span><span class="nav-label">任务中心</span></a>
    <a href="/notification-center" class="cc-nav-item"><span class="nav-icon">🔔</span><span class="nav-label">通知中心</span></a>
    <div class="cc-nav-group-label">系统管理</div>
    <a href="/big-screen" class="cc-nav-item"><span class="nav-icon">🖥️</span><span class="nav-label">监控大屏</span></a>
    <a href="/nurse-station" class="cc-nav-item"><span class="nav-icon">🏥</span><span class="nav-label">护士站大屏</span></a>
  </nav>
</aside>
```

## Header Structure
```html
<header class="cc-header">
  <div class="cc-header-left">
    <h1 class="cc-header-title">页面标题</h1>
  </div>
  <div class="cc-header-right">
    <div class="cc-header-search">
      <span class="search-icon">🔍</span>
      <input type="text" placeholder="搜索...">
    </div>
    <div class="cc-header-bell" title="通知">🔔<span class="bell-count">12</span></div>
    <div class="cc-header-user">
      <div class="user-info">
        <div class="user-name">张医生</div>
        <div class="user-role">ICU 重症医学科</div>
      </div>
    </div>
  </div>
</header>
```

## Stats Row Pattern
```html
<div class="cc-stats-row cols-5">
  <div class="cc-stat-card"><div class="cc-stat-icon blue">📊</div><div class="cc-stat-info"><div class="cc-stat-label">标签</div><div class="cc-stat-value info">数值</div><div class="cc-stat-change up">较昨日 +N ↑</div></div></div>
</div>
```

## Table Pattern
```html
<div class="cc-card">
  <div class="cc-card-header"><h3>标题</h3><div class="cc-card-actions">筛选控件</div></div>
  <div class="cc-table-container">
    <table class="cc-table"><thead><tr><th>列1</th></tr></thead><tbody><tr><td>数据</td></tr></tbody></table>
  </div>
  <div class="cc-pagination">...</div>
</div>
```

## Badge Colors
- 紧急/urgent: cc-badge critical (red)
- 高危/high: cc-badge high (orange) 
- 中等/medium: cc-badge medium (yellow)
- 低风险/low: cc-badge low (green)
- 正常/normal: cc-badge info (blue)

## Key CSS Classes Available (from design-system.css)
- Layout: cc-layout, cc-sidebar, cc-main, cc-content, cc-header
- Cards: cc-card, cc-card-header, cc-card-body, cc-stats-row, cc-stat-card
- Tables: cc-table, cc-table-container
- Badges: cc-badge (critical/high/medium/low/info/stable)
- Buttons: cc-btn, cc-btn-primary, cc-btn-danger, cc-btn-outline
- Form: cc-form-group, cc-form-label, cc-form-input, cc-form-select
- Tabs: cc-tabs, cc-tab, cc-tab.active
- Modal: cc-modal-overlay, cc-modal
- Utilities: cc-flex, cc-gap-2, cc-gap-4, cc-mt-4, cc-mb-4, cc-text-sm, cc-text-muted
