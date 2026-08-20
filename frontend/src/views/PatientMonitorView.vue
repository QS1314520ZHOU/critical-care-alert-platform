<script setup lang="ts">
import { onMounted } from 'vue'
import { Heart, Gauge } from 'lucide-vue-next'
import PatientContextHeader from '../components/common/PatientContextHeader.vue'
import { useWorkbenchStore } from '../stores/workbench'

const store = useWorkbenchStore()

onMounted(async () => {
  if (store.patients.length === 0) {
    await store.fetchPatients()
  }
})
</script>

<template>
  <div class="patient-monitor-view">
    <PatientContextHeader :patient="store.selectedPatient" />

    <div class="monitor-grid">
      <!-- Left: Real-time Vital Sign Monitors -->
      <div class="vital-signs-card card">
        <div class="card-header">
          <h3 class="panel-title">
            <Heart class="panel-icon text-critical" />
            床旁实时生命体征 (Bedside Vital Signs)
          </h3>
          <span class="live-pill">实时推流</span>
        </div>

        <div class="vitals-matrix">
          <div class="vital-tile heart-rate">
            <div class="tile-top">
              <span class="vital-name">心率 HR</span>
              <span class="vital-unit">bpm</span>
            </div>
            <div class="tile-value">
              118
            </div>
            <div class="tile-range">
              参考: 60 - 100
            </div>
          </div>

          <div class="vital-tile blood-pressure">
            <div class="tile-top">
              <span class="vital-name">无创血压 NIBP</span>
              <span class="vital-unit">mmHg</span>
            </div>
            <div class="tile-value">
              84/52
            </div>
            <div class="tile-range">
              平均动脉压 MAP: 62
            </div>
          </div>

          <div class="vital-tile spo2">
            <div class="tile-top">
              <span class="vital-name">脉搏血氧 SpO2</span>
              <span class="vital-unit">%</span>
            </div>
            <div class="tile-value">
              91
            </div>
            <div class="tile-range">
              鼻导管吸氧 4L/min
            </div>
          </div>

          <div class="vital-tile resp-rate">
            <div class="tile-top">
              <span class="vital-name">呼吸频率 RR</span>
              <span class="vital-unit">bpm</span>
            </div>
            <div class="tile-value">
              28
            </div>
            <div class="tile-range">
              浅快呼吸
            </div>
          </div>

          <div class="vital-tile temp">
            <div class="tile-top">
              <span class="vital-name">体温 Temp</span>
              <span class="vital-unit">°C</span>
            </div>
            <div class="tile-value">
              38.9
            </div>
            <div class="tile-range">
              高热
            </div>
          </div>

          <div class="vital-tile urine">
            <div class="tile-top">
              <span class="vital-name">近4小时尿量</span>
              <span class="vital-unit">mL</span>
            </div>
            <div class="tile-value">
              85
            </div>
            <div class="tile-range">
              少尿 (&lt; 0.5 mL/kg/h)
            </div>
          </div>
        </div>
      </div>

      <!-- Right: Organ Dysfunction & Scoring -->
      <div class="scoring-card card">
        <div class="card-header">
          <h3 class="panel-title">
            <Gauge class="panel-icon text-primary" />
            多器官功能障碍评分 (SOFA-2 / NEWS2)
          </h3>
        </div>

        <div class="score-breakdown">
          <div class="score-hero">
            <div class="hero-item">
              <span class="hero-label">SOFA-2 动态总分</span>
              <span class="hero-value text-critical">8</span>
              <span class="hero-trend">较入科 +4 分</span>
            </div>
            <div class="hero-item">
              <span class="hero-label">NEWS2 早期预警</span>
              <span class="hero-value text-high">9</span>
              <span class="hero-trend">极高危</span>
            </div>
          </div>

          <div class="organ-list">
            <div class="organ-row critical-bg">
              <span class="organ-name">循环系统 (Cardiovascular)</span>
              <span class="organ-desc">去甲肾上腺素 0.15 ug/kg/min 持续泵入</span>
              <span class="organ-score">+3 分</span>
            </div>
            <div class="organ-row warning-bg">
              <span class="organ-name">呼吸系统 (Respiratory)</span>
              <span class="organ-desc">PaO2/FiO2 = 240 (轻中度低氧)</span>
              <span class="organ-score">+2 分</span>
            </div>
            <div class="organ-row warning-bg">
              <span class="organ-name">肾脏功能 (Renal)</span>
              <span class="organ-desc">肌酐 182 umol/L 伴尿量减少</span>
              <span class="organ-score">+2 分</span>
            </div>
            <div class="organ-row normal-bg">
              <span class="organ-name">凝血与肝脏 (Coagulation & Hepatic)</span>
              <span class="organ-desc">血小板 120 x10^9/L, 总胆红素正常</span>
              <span class="organ-score">+1 分</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.patient-monitor-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.monitor-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.25rem;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1rem;
}

.panel-icon {
  width: 1.25rem;
  height: 1.25rem;
}

.live-pill {
  background-color: var(--color-success-bg);
  color: var(--color-success);
  border: 1px solid var(--color-success-border);
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: var(--radius-full);
  font-weight: 600;
}

.vitals-matrix {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1rem;
  padding: 1.25rem;
}

.vital-tile {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem;
  display: flex;
  flex-direction: column;
}

.tile-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.25rem;
}

.vital-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.vital-unit {
  font-size: 0.6875rem;
  color: var(--text-muted);
}

.tile-value {
  font-size: 2rem;
  font-weight: 700;
  font-family: var(--font-mono);
  color: var(--text-primary);
  line-height: 1.2;
}

.tile-range {
  font-size: 0.6875rem;
  color: var(--text-muted);
  margin-top: 0.35rem;
}

.heart-rate .tile-value { color: var(--color-critical); }
.blood-pressure .tile-value { color: var(--color-high); }
.spo2 .tile-value { color: var(--color-info); }
.temp .tile-value { color: var(--color-critical); }

.score-breakdown {
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.score-hero {
  display: flex;
  gap: 1rem;
}

.hero-item {
  flex: 1;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-label {
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.hero-value {
  font-size: 2.25rem;
  font-weight: 800;
  font-family: var(--font-mono);
  line-height: 1.2;
}

.hero-trend {
  font-size: 0.75rem;
  font-weight: 600;
}

.text-critical { color: var(--color-critical); }
.text-high { color: var(--color-high); }
.text-primary { color: var(--primary-600); }

.organ-list {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.organ-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.75rem 1rem;
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
  font-size: 0.8125rem;
}

.organ-row.critical-bg {
  background-color: var(--color-critical-bg);
  border-color: var(--color-critical-border);
  color: var(--color-critical-text);
}

.organ-row.warning-bg {
  background-color: var(--color-warning-bg);
  border-color: var(--color-warning-border);
  color: var(--color-warning-text);
}

.organ-row.normal-bg {
  background-color: var(--bg-subtle);
  border-color: var(--border-color);
  color: var(--text-secondary);
}

.organ-name {
  font-weight: 600;
}

.organ-score {
  font-weight: 700;
  font-family: var(--font-mono);
}
</style>
