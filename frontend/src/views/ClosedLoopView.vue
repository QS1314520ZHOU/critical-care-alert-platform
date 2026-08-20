<script setup lang="ts">
import { ref } from 'vue'
import { Cpu, ShieldAlert, Power, Activity } from 'lucide-vue-next'

const isSimulating = ref(false)
const targetMap = ref(65)
const currentSimulatedMap = ref(58)
const simulatedInfusionRate = ref(0.12)
const emergencyStopped = ref(false)

function toggleSimulation() {
  if (emergencyStopped.value) return
  isSimulating.value = !isSimulating.value
}

function emergencyStop() {
  emergencyStopped.value = true
  isSimulating.value = false
  simulatedInfusionRate.value = 0
}

function resetSimulation() {
  emergencyStopped.value = false
  isSimulating.value = false
  currentSimulatedMap.value = 58
  simulatedInfusionRate.value = 0.12
}
</script>

<template>
  <div class="closed-loop-view">
    <!-- Mandatory Safety Warning Banner -->
    <div class="safety-banner">
      <ShieldAlert class="banner-icon" />
      <div class="banner-text">
        <h4>⚠️ 生理闭环控制 — 仅限科研仿真研究 (SIMULATION_ONLY)</h4>
        <p>
          本模块严格运行在离线数字仿真沙箱中，未连接任何真实输注泵或呼吸机硬件设备。所有推演建议均为算法模拟结果，严禁直接作为真实临床医嘱执行。
        </p>
      </div>
    </div>

    <div class="sim-grid">
      <!-- Controller Status & Emergency Stop -->
      <div class="sim-control-card card">
        <div class="card-header">
          <div class="header-title">
            <Cpu class="header-icon" />
            <h3>闭环血压调节算法仿真控制器</h3>
          </div>
          <span class="sim-tag">研究仿真环境</span>
        </div>

        <div class="card-body">
          <div class="state-indicator-row">
            <span class="state-label">闭环状态机:</span>
            <span
              v-if="emergencyStopped"
              class="state-pill stopped"
            >已紧急切断 (EMERGENCY STOPPED)</span>
            <span
              v-else-if="isSimulating"
              class="state-pill running"
            >仿真计算运行中 (SIMULATING)</span>
            <span
              v-else
              class="state-pill standby"
            >待机就绪 (STANDBY)</span>
          </div>

          <div class="sim-params-box mt-2">
            <div class="param-row">
              <span class="param-label">模拟目标平均动脉压 (Target MAP):</span>
              <span class="param-val">{{ targetMap }} mmHg</span>
            </div>
            <div class="param-row">
              <span class="param-label">当前仿真生成 MAP:</span>
              <span class="param-val text-high">{{ currentSimulatedMap }} mmHg</span>
            </div>
            <div class="param-row">
              <span class="param-label">推荐模拟输注速率 (去甲肾):</span>
              <span class="param-val text-primary">{{ simulatedInfusionRate }} ug/kg/min (模拟结果)</span>
            </div>
          </div>

          <div class="sim-btn-toolbar mt-3">
            <button
              class="btn"
              :class="isSimulating ? 'btn-secondary' : 'btn-primary'"
              :disabled="emergencyStopped"
              @click="toggleSimulation"
            >
              <Power class="btn-icon" />
              {{ isSimulating ? '暂停仿真推演' : '启动闭环推演' }}
            </button>

            <button
              class="btn btn-danger"
              @click="emergencyStop"
            >
              <ShieldAlert class="btn-icon" /> 仿真紧急停机 (Emergency Stop)
            </button>

            <button
              v-if="emergencyStopped"
              class="btn btn-secondary"
              @click="resetSimulation"
            >
              重置仿真沙箱
            </button>
          </div>
        </div>
      </div>

      <!-- Simulation Output Logs -->
      <div class="sim-log-card card">
        <div class="card-header">
          <h3 class="panel-title">
            <Activity class="panel-icon text-primary" />
            仿真推演日志 (Simulated Closed-Loop Logs)
          </h3>
        </div>
        <div class="log-console">
          <p class="log-line">
            [SYSTEM] 仿真沙箱初始化完成，安全隔离网闸已就绪 (Isolation: ENABLED)
          </p>
          <p class="log-line">
            [SAFETY] 真实设备接口状态: DISCONNECTED (禁止硬件控制)
          </p>
          <p
            v-if="isSimulating"
            class="log-line text-info"
          >
            [PID_SIM] 误差 e(t) = -7 mmHg, 步长调整量 Δu = +0.02 ug/kg/min (模拟数据)
          </p>
          <p
            v-if="emergencyStopped"
            class="log-line text-critical"
          >
            [ALARM] 仿真紧急停止触发，模拟输注泵速率已强制清零。
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.closed-loop-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.safety-banner {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 1.25rem;
  background-color: var(--color-critical-bg);
  border: 2px solid var(--color-critical-border);
  border-radius: var(--radius-md);
  color: var(--color-critical-text);
}

.banner-icon {
  width: 2rem;
  height: 2rem;
  color: var(--color-critical);
  flex-shrink: 0;
}

.banner-text h4 {
  color: var(--color-critical-text);
  font-size: 1rem;
  margin-bottom: 0.25rem;
}

.banner-text p {
  font-size: 0.8125rem;
  color: var(--color-critical-text);
  line-height: 1.5;
}

.sim-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 1.25rem;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.header-icon {
  width: 1.25rem;
  height: 1.25rem;
  color: var(--primary-600);
}

.sim-tag {
  background-color: rgba(234, 179, 8, 0.2);
  color: #854d0e;
  border: 1px solid rgba(234, 179, 8, 0.4);
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: var(--radius-sm);
  font-weight: 600;
}

.state-indicator-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.state-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.state-pill {
  padding: 0.25rem 0.75rem;
  border-radius: var(--radius-full);
  font-size: 0.75rem;
  font-weight: 700;
}

.state-pill.standby { background-color: var(--bg-subtle); color: var(--text-secondary); }
.state-pill.running { background-color: var(--color-info-bg); color: var(--color-info-text); }
.state-pill.stopped { background-color: var(--color-critical-bg); color: var(--color-critical-text); }

.sim-params-box {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.param-row {
  display: flex;
  justify-content: space-between;
  font-size: 0.875rem;
}

.param-label { color: var(--text-secondary); }
.param-val { font-weight: 700; font-family: var(--font-mono); }

.text-high { color: var(--color-high); }
.text-primary { color: var(--primary-600); }
.text-critical { color: var(--color-critical); }
.text-info { color: var(--color-info); }

.sim-btn-toolbar {
  display: flex;
  gap: 0.75rem;
}

.log-console {
  padding: 1rem;
  background-color: #0f172a;
  color: #cbd5e1;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  border-radius: 0 0 var(--radius-md) var(--radius-md);
  min-height: 220px;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.log-line {
  line-height: 1.4;
}

.mt-2 { margin-top: 0.75rem; }
.mt-3 { margin-top: 1.25rem; }
</style>
