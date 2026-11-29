<template>
  <div class="tf-page">
    <HeroPanel>
      <template #title>任务中心 <span class="tf-hero-mint">· 规划与交付</span></template>
      <template #sub>
        查看执行模型与智能体、任务进度及研究报告。完工自动归档报告，执行结果由独立账号自动验收。
      </template>
    </HeroPanel>

    <div v-if="objectives.length" class="tf-card" style="margin-bottom:16px">
      <h3>长期研究目标 · 自主推进</h3>
      <p class="tf-dim">每轮自主诊断、修改源码和实测；交付验收通过后，未解决的目标继续下一轮。</p>
      <el-table :data="objectives" size="small">
        <el-table-column label="原始任务" width="105"><template #default="{ row }"><router-link :to="`/missions/${row.root_mission_id}`">#{{ row.root_mission_id }}</router-link></template></el-table-column>
        <el-table-column prop="model" label="模型" min-width="190" />
        <el-table-column label="目标状态" width="140"><template #default="{ row }">{{ objectiveStates[row.state] || row.state }}</template></el-table-column>
        <el-table-column prop="cycles" label="接续轮数" width="90" />
        <el-table-column label="当前执行" width="150"><template #default="{ row }"><router-link :to="`/missions/${row.current_mission_id}`">#{{ row.current_mission_id }}</router-link> · {{ row.current_task_status }}</template></el-table-column>
        <el-table-column label="最近决策" min-width="250"><template #default="{ row }">{{ row.last_decision?.reason || '等待当前轮结束后判断下一步' }}</template></el-table-column>
      </el-table>
    </div>

    <div class="tf-card">
      <div class="tf-missions-toolbar">
        <el-radio-group v-model="filter" @change="load" size="small">
          <el-radio-button v-for="f in filters" :key="f.value" :value="f.value">{{ f.label }}</el-radio-button>
        </el-radio-group>
        <el-button
          v-if="auth.user && ['ADMIN', 'MANAGER', 'ENGINEER'].includes(auth.user.role)"
          type="primary" size="small" @click="openCreate">新建任务</el-button>
      </div>

      <el-table :data="items" size="small">
        <el-table-column prop="id" label="#" width="56" />
        <el-table-column label="目标" min-width="320">
          <template #default="{ row }">
            <router-link class="tf-mono tf-link" :to="`/missions/${row.id}`">{{ goalBrief(row.goal) }}</router-link>
          </template>
        </el-table-column>
        <el-table-column label="模型 / 执行智能体" min-width="245">
          <template #default="{ row }">
            <div class="tf-mono">{{ row.result?.model || row.model || '未记录模型' }}</div>
            <div class="tf-dim" :title="row.agent_session_id || ''">
              {{ row.claimed_by || agentName(row.agent_session_id) || '未指派智能体' }}
              <span v-if="!row.claimed_by"> · 待执行</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="研究报告" width="105">
          <template #default="{ row }">
            <router-link v-if="row.report_id" class="tf-link" :to="`/reports?report_id=${row.report_id}`">报告 #{{ row.report_id }}</router-link>
            <span v-else class="tf-dim">{{ row.report_owed ? '待补归档' : '完工后归档' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="repo" label="仓库" width="130" />
        <el-table-column label="状态" width="150">
          <template #default="{ row }"><StatusBadge :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="预算（工具/墙钟）" width="170">
          <template #default="{ row }">
            <span class="tf-mono tf-dim">
              {{ row.budget?.max_tool_calls ?? '—' }} 次 / {{ Math.round((row.budget?.max_wall_seconds ?? 0) / 60) }} 分
            </span>
          </template>
        </el-table-column>
        <el-table-column label="心跳" width="92">
          <template #default="{ row }">
            <span :class="['tf-mono', heartbeatClass(row)]">{{ fmtAgo(now, parseT(row.heartbeat_at)) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="会话事件" width="90">
          <template #default="{ row }">
            <router-link v-if="row.session_id" class="tf-mono tf-link" :to="`/sessions/${row.session_id}`">
              #{{ row.session_id }}
            </router-link>
            <span v-else class="tf-dim">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建" width="140">
          <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="createDialog" title="新建任务" width="min(560px, 94vw)">
      <el-form label-position="top">
        <el-form-item label="任务目标（给智能体的完整指令）" required>
          <el-input v-model="form.goal" type="textarea" :rows="5"
            placeholder="例：检查指定能耗数据集的完整性，生成质量报告，运行独立检查后提请验收" />
        </el-form-item>
        <el-button :loading="drafting" :disabled="!modelReady || form.goal.trim().length < 10 || form.goal.length > 6000" @click="draftGoal">GPT 规划任务</el-button>
        <p class="tf-form-hint">将当前目标发送给模型生成草稿，确认后可填入目标；不会自动创建或执行任务。</p>
        <el-form-item label="预声明验收标准（每行一条）">
          <el-input v-model="form.acceptance_criteria_text" type="textarea" :rows="4"
            placeholder="例：实现质量守恒检查\n补充可复现回归测试\n所有相关测试通过" />
          <p class="tf-form-hint">任务创建时冻结；GPT 草稿中的验收标准会自动填入此处。留空则标记为未声明，不会自动判定通过。</p>
        </el-form-item>
        <div v-if="draft" class="tf-draft-preview">
          <p><b>规划草稿</b> · {{ draftModel }}</p>
          <p>{{ draft.goal }}</p>
          <b>执行步骤</b><ol><li v-for="(step, i) in draft.steps" :key="i">{{ step }}</li></ol>
          <b>验收标准</b><ul><li v-for="(criterion, i) in draft.acceptance_criteria" :key="i">{{ criterion }}</li></ul>
          <el-button size="small" @click="applyDraft">采用草稿</el-button>
        </div>
        <el-form-item label="执行智能体 session" required>
          <el-select v-model="form.agent_session_id" style="width:100%" placeholder="选择常驻智能体">
            <el-option v-for="a in residentSessions.filter(s => s.enabled)" :key="a.agent_session_id" :value="a.agent_session_id" :label="`${a.worker_id} · ${a.model}`" />
          </el-select>
          <p>当前支持脱敏源码审查和开发任务规划；专用修复任务包含隔离测试与补丁附件。</p>
        </el-form-item>
        <el-form-item label="仓库" required>
          <el-select v-model="form.repo" style="width: 220px">
            <el-option v-for="r in repos" :key="r" :label="r" :value="r" />
          </el-select>
          <span class="tf-form-hint">基线：{{ form.base_ref || 'main' }}</span>
        </el-form-item>
        <el-form-item label="基线分支">
          <el-input v-model="form.base_ref" style="width: 220px" placeholder="main" />
        </el-form-item>
        <el-form-item label="预算">
          <div class="tf-budget-row">
            <span class="tf-dim">工具调用</span>
            <el-input-number v-model="form.max_tool_calls" :min="5" :max="500" size="small" />
            <span class="tf-dim">墙钟（分）</span>
            <el-input-number v-model="form.max_wall_minutes" :min="5" :max="480" size="small" />
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :disabled="drafting || form.goal.trim().length < 10 || !form.agent_session_id" @click="submit">排队任务</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import request from '@/api/request'
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { missionApi, factoryApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { usePolling } from '@/composables/usePolling'
import { fmtAgo, parseT } from '@/utils/time'
import HeroPanel from '@/components/HeroPanel.vue'
import StatusBadge from '@/components/StatusBadge.vue'

const auth = useAuthStore()
const router = useRouter()
const items = ref<any[]>([])
const now = ref(Date.now())
const filter = ref('')
const objectives = ref<any[]>([])
const objectiveStates: Record<string,string> = { active:'持续研究中', waiting_budget:'等待预算恢复', blocked:'能力或数据缺口', resolved:'目标验证通过', stopped:'已停止' }
const createDialog = ref(false)
const repos = ref<string[]>([])
const residentSessions = ref<any[]>([])
const modelReady = ref(false), drafting = ref(false), draft = ref<any>(null), draftModel = ref('')
const filters = [
  { label: '全部', value: '' },
  { label: '排队', value: 'queued' },
  { label: '进行中', value: 'running' },
  { label: '待验收', value: 'awaiting_acceptance' },
  { label: '成功', value: 'succeeded' },
  { label: '失败', value: 'failed' },
]
const form = ref({
  agent_session_id: residentSessions.value.find(s => s.enabled)?.agent_session_id || '', goal: '', repo: repos.value[0] || '', base_ref: 'main',
  max_tool_calls: 80, max_wall_minutes: 120, acceptance_criteria_text: '',
})

function agentName(sid?: string) {
  return residentSessions.value.find(a => a.agent_session_id === sid)?.worker_id || sid
}
function goalBrief(goal: string) {
  try { const task = JSON.parse(goal); if (task.schema === 'research-work-package/v1') goal = task.objective } catch {}
  return goal.length > 60 ? goal.slice(0, 60) + '…' : goal
}
function fmtTime(t?: string) {
  return t ? t.replace('T', ' ').replace(/\.\d+.*$/, '') : '—'
}
function heartbeatClass(row: any) {
  if (!['claimed', 'running'].includes(row.status)) return 'tf-dim'
  return Date.now() - parseT(row.heartbeat_at as any) < 60_000 ? 'tf-hb-live' : 'tf-hb-stale'
}

async function load() {
  const params = filter.value ? { status: filter.value } : {}
  const [res, goals] = await Promise.all([missionApi.list(params), request.get<any>('/tensor/factory/objectives')])
  objectives.value = goals.items || []
  items.value = res.items || []
}

function openCreate() {
  draft.value = null
  form.value = { agent_session_id: residentSessions.value.find(s => s.enabled)?.agent_session_id || '', goal: '', repo: repos.value[0] || '', base_ref: 'main', max_tool_calls: 80, max_wall_minutes: 120, acceptance_criteria_text: '' }
  createDialog.value = true
}

async function draftGoal() {
  drafting.value = true; draft.value = null
  const originalGoal = form.value.goal
  try {
    const result = await factoryApi.draftTask(originalGoal)
    if (createDialog.value && form.value.goal === originalGoal) {
      draft.value = result.draft; draftModel.value = result.model
    }
  } catch (e: any) { ElMessage.error(e.message) }
  finally { drafting.value = false }
}
function applyDraft() {
  form.value.goal = `${draft.value.goal}\n\n执行步骤：\n${draft.value.steps.map((s: string, i: number) => `${i + 1}. ${s}`).join('\n')}`
  form.value.acceptance_criteria_text = (draft.value.acceptance_criteria || []).join('\n')
  draft.value = null
}

async function submit() {
  try {
    const acceptanceCriteria = form.value.acceptance_criteria_text
      .split(/\r?\n/)
      .map(line => line.trim())
      .filter(Boolean)
      .map(statement => ({ statement, required: true, requires_code: true, requires_test: true }))
    const res = await missionApi.create({
      goal: form.value.goal.trim(),
      repo: form.value.repo,
      base_ref: form.value.base_ref.trim() || 'main',
      ...(acceptanceCriteria.length ? { acceptance_criteria: acceptanceCriteria } : {}),
      runner: 'native',
      agent_session_id: form.value.agent_session_id || undefined,
      budget: {
        max_tool_calls: form.value.max_tool_calls,
        max_wall_seconds: form.value.max_wall_minutes * 60,
      },
    })
    ElMessage.success(`任务 #${res.id} 已排队（会话 #${res.session_id}）`)
    createDialog.value = false
    router.push(`/missions/${res.id}`)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

const { start, stop } = usePolling(load, 8000)
let clock: number | undefined
onMounted(async () => {
  try {
    const config = await factoryApi.config()
    repos.value = config.projects.map((p: any) => p.id)
    residentSessions.value = (await factoryApi.agents()).sessions
    modelReady.value = (await factoryApi.model()).configured
    await load()
  } catch (e: any) { ElMessage.error(e.message) }
  start()
  clock = window.setInterval(() => (now.value = Date.now()), 1000)
})
onUnmounted(() => { stop(); if (clock) clearInterval(clock) })
</script>

<style scoped lang="scss">
.tf-missions-toolbar {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 12px;
}
.tf-link { color: var(--tf-navy-700); text-decoration: none; }
.tf-link:hover { text-decoration: underline; }
.tf-dim { color: #a5aeb8; font-size: 12px; }
.tf-hb-live { color: #2fae8b; }
.tf-hb-stale { color: #c24545; }
.tf-form-hint { margin-left: 12px; font-size: 12px; color: #a5aeb8; }
.tf-budget-row {
  display: flex; align-items: center; gap: 10px;
  .tf-dim { flex-shrink: 0; }
}
.tf-draft-preview { margin: 16px 0; padding: 16px; border: 1px solid #d5e1df; border-radius: 8px; overflow-wrap: anywhere; }
</style>
