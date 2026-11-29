<template>
  <div class="tf-page">
    <HeroPanel>
      <template #title>
        任务 #{{ mission?.id ?? '…' }}
        <span class="tf-hero-mint">· {{ mission?.repo || '' }}</span>
      </template>
      <template #sub>{{ mission?.goal || '加载中…' }}</template>
    </HeroPanel>

    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" />
    <el-row v-if="mission" :gutter="16">
      <el-col :xs="24" :md="8">
        <div class="tf-card" v-if="mission.parent_mission_id || mission.co_repos?.length">
          <div class="tf-card-title">编排关系</div>
          <div class="tf-md-meta">
            <div class="tf-md-row" v-if="mission.parent_mission_id"><span>父任务</span>
              <router-link class="tf-mono tf-link"
                :to="`/missions/${mission.parent_mission_id}`">#{{ mission.parent_mission_id }}</router-link>
            </div>
            <div class="tf-md-row" v-if="mission.co_repos?.length"><span>协同仓库</span>
              <span class="tf-mono">{{ mission.co_repos.join(' + ') }}</span>
            </div>
          </div>
        </div>

        <div class="tf-card">
          <div class="tf-card-title">任务状态</div>
          <div class="tf-md-meta">
            <div class="tf-md-row"><span>状态</span><StatusBadge :status="mission.status" /></div>
            <div class="tf-md-row"><span>执行模型</span><span class="tf-mono">{{ mission.result?.model || mission.model || '未记录' }}</span></div>
            <div class="tf-md-row"><span>执行智能体</span><span class="tf-mono">{{ mission.claimed_by || '尚未领取' }}</span></div>
            <div class="tf-md-row" v-if="mission.agent_session_id"><span>Agent Session</span><span class="tf-mono" style="overflow-wrap:anywhere;max-width:72%">{{ mission.agent_session_id }}</span></div>
            <div class="tf-md-row"><span>研究报告</span>
              <router-link v-if="mission.report_id" class="tf-link" :to="`/reports?report_id=${mission.report_id}`">查看报告 #{{ mission.report_id }}</router-link>
              <span v-else>{{ mission.report_owed ? '待补归档' : '完工后自动归档' }}</span>
            </div>
            <div class="tf-md-row"><span>分支</span><span class="tf-mono">agent/m{{ mission.id }}</span></div>
            <div class="tf-md-row"><span>基线</span><span class="tf-mono">{{ mission.base_ref }}</span></div>
            <div class="tf-md-row"><span>心跳</span>
              <span :class="['tf-mono', hbClass]">{{ fmtAgo(now, parseT(mission.heartbeat_at)) }}</span>
            </div>
            <div class="tf-md-row"><span>HEAD</span>
              <span class="tf-mono">{{ mission.result?.progress?.head?.slice(0, 10) || '—' }}</span>
            </div>
            <div class="tf-md-row"><span>创建</span><span class="tf-mono">{{ fmtTime(mission.created_at) }}</span></div>
            <div class="tf-md-row" v-if="mission.finished_at"><span>结束</span>
              <span class="tf-mono">{{ fmtTime(mission.finished_at) }}</span>
            </div>
          </div>
          <el-button
            v-if="canStop" size="small" type="danger" plain style="margin-top: 10px"
            :loading="stopping" @click="doStop">终止任务</el-button>
        </div>

        <div class="tf-card" v-if="budget">
          <div class="tf-card-title">预算消耗</div>
          <div v-for="b in budgetBars" :key="b.label" class="tf-md-budget">
            <div class="tf-md-budget-head">
              <span>{{ b.label }}</span>
              <span class="tf-mono tf-dim">{{ b.used }} / {{ b.max }}</span>
            </div>
            <el-progress :percentage="b.pct" :stroke-width="8"
              :color="b.pct >= 100 ? '#c24545' : b.pct >= 80 ? '#e08e45' : '#58c9a9'" />
          </div>
        </div>

        <div class="tf-card" v-if="approvals.length">
          <div class="tf-card-title">验收裁定</div>
          <div v-for="a in approvals" :key="a.id" class="tf-md-approval">
            <div class="tf-rs">
              <span class="tf-mono">#{{ a.id }}</span>
              <StatusBadge :status="a.status === 'pending' ? 'pending' : a.status" />
            </div>
            <div class="tf-md-evidence">{{ a.reason || a.evidence || '（无说明）' }}</div>
            <div v-if="a.status === 'pending' && isAdmin" style="margin-top: 8px">
              <el-input v-model="decisionNote" size="small" placeholder="裁定意见（可选）" />
              <div style="display: flex; gap: 8px; margin-top: 8px">
                <el-button size="small" type="success" :loading="deciding" @click="decide(a.id, 'approved')">
                  批准验收
                </el-button>
                <el-button size="small" type="danger" plain :loading="deciding" @click="decide(a.id, 'rejected')">
                  驳回
                </el-button>
              </div>
            </div>
            <div v-else-if="a.decided_by" class="tf-dim tf-mono" style="margin-top: 6px">
              {{ a.decided_by }} · {{ fmtTime(a.decided_at) }}{{ a.decision_note ? ` · ${a.decision_note}` : '' }}
            </div>
          </div>
        </div>

        <div class="tf-card" v-if="mission.result?.artifacts?.length">
          <div class="tf-card-title">交付物</div>
          <div v-for="file in mission.result.artifacts" :key="file.name" class="tf-md-row">
            <span>{{ file.name }} · {{ file.size_bytes }} 字节</span>
            <el-button link @click="download(file.name)">校验并下载</el-button>
          </div>
        </div>
        <div class="tf-card" v-if="terminalNote">
          <div class="tf-card-title">终态摘要</div>
          <pre class="tf-mono tf-md-json">{{ pretty(terminalNote) }}</pre>
        </div>
      </el-col>

      <el-col :xs="24" :md="16">

        <section class="tf-card" aria-labelledby="mission-attempts-title">
          <div class="tf-card-title">
            <span id="mission-attempts-title">执行记录</span>
            <span class="tf-dim" style="margin-left: auto">已载入 {{ attempts.length }} 次 · 最近执行在前</span>
          </div>
          <div class="tf-md-attempt-acceptance">
            <span>任务验收</span>
            <StatusBadge :status="acceptanceState.status" :label="acceptanceState.label" />
          </div>
          <p class="tf-md-attempt-note">每条记录对应一次领取和执行。执行结束或交验后，任务仍需按验收裁定确认结果。</p>
          <el-alert v-if="attemptsError" :title="attemptsError" type="warning" :closable="false" show-icon />
          <div v-if="!attemptsLoaded && !attemptsError" class="tf-md-empty" role="status">正在加载执行记录…</div>
          <div v-else-if="attemptsLoaded && !attempts.length" class="tf-md-empty">
            尚无已观察到的执行记录。历史任务可能早于执行记录启用时间。
          </div>
          <div v-if="attempts.length" class="tf-md-attempt-list">
            <article v-for="attempt in attempts" :key="attempt.attempt_id" class="tf-md-attempt">
              <div class="tf-md-attempt-heading">
                <strong>第 {{ attempt.attempt_number }} 次执行</strong>
                <StatusBadge :status="attempt.status === 'awaiting_acceptance' ? 'pending' : attempt.status"
                  :label="attemptStatusLabel(attempt.status)" />
                <span class="tf-dim tf-mono" :title="attempt.attempt_id">{{ attempt.attempt_id.slice(0, 8) }}</span>
              </div>
              <dl class="tf-md-attempt-facts">
                <div><dt>执行者</dt><dd class="tf-mono">{{ attempt.worker_id || '未记录' }}</dd></div>
                <div><dt>运行器 / 模型</dt><dd>{{ attempt.runner || '未记录' }} / {{ attempt.model || '未记录' }}</dd></div>
                <div><dt>领取时间</dt><dd class="tf-mono" :title="attempt.claimed_at || undefined">{{ fmtTime(attempt.claimed_at) }}</dd></div>
                <div><dt>开始时间</dt><dd class="tf-mono" :title="attempt.started_at || undefined">{{ attempt.started_at ? fmtTime(attempt.started_at) : '未记录' }}</dd></div>
                <div><dt>最近心跳</dt><dd class="tf-mono" :title="attempt.heartbeat_at || undefined">
                  {{ fmtTime(attempt.heartbeat_at) }}
                  <span v-if="!attempt.finished_at && attempt.heartbeat_at" class="tf-dim"> · {{ fmtAgo(now, parseT(attempt.heartbeat_at)) }}</span>
                </dd></div>
                <div><dt>结束时间</dt><dd class="tf-mono" :title="attempt.finished_at || undefined">
                  {{ attempt.finished_at ? fmtTime(attempt.finished_at) : '尚未记录结束' }}
                </dd></div>
              </dl>
              <div class="tf-md-attempt-reason"><span>结束原因</span>
                <p>{{ attempt.end_reason ? attemptEndReasonLabel(attempt.end_reason) : (attempt.finished_at ? '未提供结束原因' : '—') }}</p>
              </div>
              <p v-if="attempt.source === 'legacy_observed'" class="tf-md-attempt-note">
                历史执行于 {{ fmtTime(attempt.observed_at) }} 首次被记录；此前未记录的信息保持未知。
              </p>
            </article>
          </div>
          <el-button v-if="hasMoreAttempts" size="small" :loading="attemptsLoading"
            class="tf-md-attempt-more" @click="refreshAttempts(true)">加载更早记录</el-button>
          <p class="tf-md-attempt-note">仅展示系统实际观察到的执行，未补造更早的执行历史。</p>
        </section>
        <div class="tf-card" v-if="children.length">
          <div class="tf-card-title">
            子任务树
            <span class="tf-dim" style="margin-left: auto">编排者派发的子任务（agent 派发/服务端包络）</span>
          </div>
          <div v-for="c in children" :key="c.id" class="tf-md-child">
            <div class="tf-rs">
              <router-link class="tf-mono tf-link" :to="`/missions/${c.id}`">#{{ c.id }}</router-link>
              <StatusBadge :status="c.status" />
              <span v-if="c.model" class="tf-mono tf-dim">{{ c.model }}</span>
            </div>
            <div class="tf-md-child-goal">{{ c.goal }}</div>
          </div>
        </div>

        <div class="tf-card">
          <div class="tf-card-title">
            开发过程事件流
            <span class="tf-dim" style="margin-left: auto">
              会话 <router-link class="tf-mono tf-link" :to="`/sessions/${mission.session_id}`">
                #{{ mission.session_id }}</router-link>
              · 增量 after_seq={{ latestSeq }} · 5s 轮询
            </span>
          </div>
          <div v-if="!events.length" class="tf-md-empty">尚无事件（agent 领取后每步工具调用都会实时上屏）。</div>
          <div v-else class="tf-md-stream">
            <div v-for="ev in events" :key="ev.seq" class="tf-md-ev"
              :class="{ 'is-open': openSeqs.has(ev.seq) }" @click="toggle(ev.seq)">
              <div class="tf-md-ev-line">
                <span class="tf-ef-dot" :style="{ background: kindColor(ev.kind) }" />
                <span class="tf-md-ev-kind" :style="{ color: kindColor(ev.kind) }">{{ kindLabel(ev.kind) }}</span>
                <span class="tf-md-ev-sum">{{ summarizeEvent(ev) }}</span>
                <span class="tf-md-ev-ago tf-mono">{{ fmtTime(ev.created_at).slice(11) }}</span>
              </div>
              <pre v-if="openSeqs.has(ev.seq)" class="tf-mono tf-md-json">{{ pretty(ev.payload) }}</pre>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { missionApi, sessionApi, approvalApi } from '@/api'
import type { MissionAttempt } from '@/api'
import { authDownload } from '@/api/request'
import { useAuthStore } from '@/stores/auth'
import { usePolling } from '@/composables/usePolling'
import { kindLabel, kindColor, summarizeEvent } from '@/utils/events'
import { fmtAgo, parseT } from '@/utils/time'
import HeroPanel from '@/components/HeroPanel.vue'
import StatusBadge from '@/components/StatusBadge.vue'

const route = useRoute()
const auth = useAuthStore()
const missionId = computed(() => Number(route.params.id))
let viewVersion = 0
let disposed = false
let refreshingVersion: number | null = null

const loadError = ref('')
const mission = ref<any>(null)
const events = ref<any[]>([])
const approvals = ref<any[]>([])
const children = ref<any[]>([])

const attempts = ref<MissionAttempt[]>([])
const attemptsLoaded = ref(false)
const attemptsLoading = ref(false)
const attemptsError = ref('')
const hasMoreAttempts = ref(false)
const nextBeforeAttempt = ref<number | null>(null)
const latestSeq = ref(0)
const now = ref(Date.now())
const openSeqs = ref(new Set<number>())
const decisionNote = ref('')
const deciding = ref(false)
const stopping = ref(false)

const acceptanceState = computed(() => {
  const status = mission.value?.approval?.status
  if (status === 'approved') return { status: 'approved', label: '已批准验收' }
  if (status === 'rejected') return { status: 'rejected', label: '验收被驳回' }
  if (status === 'pending' || mission.value?.status === 'awaiting_acceptance') {
    return { status: 'pending', label: '等待验收裁定' }
  }
  return { status: 'not_run', label: '未提供验收裁定' }
})

function attemptStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    claimed: '已领取', running: '执行中', awaiting_acceptance: '已交验',
    succeeded: '执行已完成', failed: '执行失败', stopped: '已停止',
    suspended: '已暂停', superseded: '已被接替', claim_revoked: '领取已撤销',
    queued: '已重新排队', cancel_requested: '正在停止',
    awaiting_pr_merge: '等待合并', revoked: '已撤销', orphan: '执行者失联',
  }
  return labels[status] || `其他执行状态（${status}）`
}

function attemptEndReasonLabel(reason: string): string {
  const labels: Record<string, string> = {
    ownership_changed: '执行归属已变更', reclaimed: '任务已被重新领取',
    claim_revoked: '本次领取已撤销', submitted_for_acceptance: '已提交验收，等待裁定',
    awaiting_pr_merge: '等待合并拉取请求', requeued: '任务已重新排队',
    owner_stopped: '用户已停止任务', suspended: '任务已暂停', revoked: '任务已撤销',
    orphaned: '执行者已失联', heartbeat_expired: '心跳超时',
    failed: '执行失败', state_changed: '任务状态已变更',
  }
  return labels[reason] || reason
}

const isAdmin = computed(() => auth.user?.role === 'ADMIN')
async function download(name: string) {
  try { await authDownload(`/tensor/factory/missions/${missionId.value}/artifacts/${encodeURIComponent(name)}`, name) }
  catch (e: any) { ElMessage.error(e.message) }
}
const canStop = computed(() =>
  ['ADMIN', 'MANAGER'].includes(auth.user?.role || '') &&
  ['queued', 'claimed', 'running'].includes(mission.value?.status))
const budget = computed(() => mission.value?.budget || null)
const hbClass = computed(() => {
  const m = mission.value
  if (!m || !['claimed', 'running'].includes(m.status)) return 'tf-dim'
  return now.value - parseT(m.heartbeat_at) < 60_000 ? 'tf-hb-live' : 'tf-hb-stale'
})

const budgetBars = computed(() => {
  const p = mission.value?.result?.progress || {}
  const bars: { label: string; used: number; max: number; pct: number }[] = []
  if (budget.value?.max_tool_calls) {
    const used = p.tool_calls ?? 0
    bars.push({
      label: '工具调用', used, max: budget.value.max_tool_calls,
      pct: Math.min(100, Math.round((used / budget.value.max_tool_calls) * 100)),
    })
  }
  const maxWall = budget.value?.max_wall_seconds ?? p.max_wall_seconds
  if (maxWall) {
    const used = p.elapsed_seconds ?? 0
    bars.push({
      label: '墙钟（分）', used: Math.round(used / 60), max: Math.round(maxWall / 60),
      pct: Math.min(100, Math.round((used / maxWall) * 100)),
    })
  }
  return bars
})

const terminalNote = computed(() => {
  const r = mission.value?.result
  if (!r || !['succeeded', 'failed', 'stopped'].includes(mission.value?.status)) return null
  const { progress, ...rest } = r
  return Object.keys(rest).length ? rest : null
})

function fmtTime(t?: string | null) {
  return t ? t.replace('T', ' ').replace(/\.\d+.*$/, '') : '—'
}
function pretty(v: any) {
  return JSON.stringify(v, null, 2)
}
function toggle(seq: number) {
  const s = new Set(openSeqs.value)
  s.has(seq) ? s.delete(seq) : s.add(seq)
  openSeqs.value = s
}

async function refreshMission() {
  const version = viewVersion
  if (refreshingVersion === version) return
  refreshingVersion = version
  const id = missionId.value
  try {
    const m = await missionApi.get(id)
    if (version !== viewVersion) return
    mission.value = m
    loadError.value = ''
    approvals.value = m.approval ? [m.approval] : []
    if (m.session_id) {
      const s = await sessionApi.get(m.session_id, latestSeq.value)
      if (version !== viewVersion) return
      if (s.events?.length) {
        events.value.push(...s.events)
        latestSeq.value = s.latest_seq
      }
    }
    // Only poll the children tree while a child is still in flight.
    if (m.parent_mission_id === null || m.parent_mission_id === undefined) {
      const inflight = children.value.length === 0 ||
        children.value.some((c: any) =>
          !['succeeded', 'failed', 'stopped', 'awaiting_acceptance'].includes(c.status))
      if (inflight) {
        const ch = await missionApi.children(id).catch(() => null)
        if (version !== viewVersion) return
        if (ch?.items) children.value = ch.items
      }
    }
  } catch (e: any) {
    if (version === viewVersion) {
      loadError.value = mission.value
        ? `无法更新，显示最近一次读取的数据：${e.message}`
        : `无法加载任务：${e.message}`
    }
  } finally {
    if (refreshingVersion === version) refreshingVersion = null
  }
}

async function refreshAttempts(older = false) {
  if (attemptsLoading.value || (older && !hasMoreAttempts.value)) return
  const version = viewVersion
  const id = missionId.value
  attemptsLoading.value = true
  try {
    const page = await missionApi.attempts(id, {
      limit: 50,
      before_attempt: older ? nextBeforeAttempt.value ?? undefined : undefined,
    })
    if (version !== viewVersion) return
    if (page.contract_version !== 1 || page.mission_id !== id ||
        page.history_scope !== 'observed_claims_only' || !Array.isArray(page.attempts)) {
      throw new Error('执行记录格式不兼容，请刷新页面或联系维护者。')
    }
    const previous = attempts.value
    const knownIds = new Set(previous.map((attempt) => attempt.attempt_id))
    const overlap = page.attempts.some((attempt) => knownIds.has(attempt.attempt_id))
    // Keep expanded history while refreshing the live page. If pages no longer
    // overlap, restart pagination rather than silently leave a gap in the ledger.
    const keepHistory = older || overlap
    const merged = new Map((keepHistory ? previous : []).map((attempt) => [attempt.attempt_id, attempt]))
    for (const attempt of page.attempts) merged.set(attempt.attempt_id, attempt)
    attempts.value = [...merged.values()].sort((a, b) => b.attempt_number - a.attempt_number)
    const oldestKnown = previous[previous.length - 1]?.attempt_number
    const oldestReturned = page.attempts[page.attempts.length - 1]?.attempt_number
    if (older || !keepHistory || oldestKnown === undefined ||
        (oldestReturned !== undefined && oldestReturned <= oldestKnown)) {
      hasMoreAttempts.value = page.has_more
      nextBeforeAttempt.value = page.next_before_attempt
    }
    attemptsLoaded.value = true
    attemptsError.value = ''
  } catch (e: any) {
    if (version === viewVersion) {
      attemptsError.value = attemptsLoaded.value
        ? `执行记录更新失败，保留最近一次读取的数据：${e.message}`
        : `暂时无法加载执行记录：${e.message}`
    }
  } finally {
    if (version === viewVersion) attemptsLoading.value = false
  }
}

async function refresh() {
  await Promise.all([refreshMission(), refreshAttempts()])
  now.value = Date.now()
}

watch(missionId, () => {
  viewVersion += 1
  mission.value = null
  events.value = []
  approvals.value = []
  children.value = []
  latestSeq.value = 0
  openSeqs.value = new Set()
  decisionNote.value = ''
  loadError.value = ''
  attempts.value = []
  attemptsLoaded.value = false
  attemptsLoading.value = false
  attemptsError.value = ''
  hasMoreAttempts.value = false
  nextBeforeAttempt.value = null
  void refresh()
})

async function decide(id: number, decision: 'approved' | 'rejected') {
  deciding.value = true
  try {
    await approvalApi.decide(id, decision, decisionNote.value || undefined)
    ElMessage.success(decision === 'approved' ? '已批准验收，任务转 succeeded' : '已驳回，任务转 failed')
    decisionNote.value = ''
    await refresh()
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    deciding.value = false
  }
}

async function doStop() {
  stopping.value = true
  try {
    await missionApi.stop(missionId.value, 'owner 手动终止')
    ElMessage.success('已下发停止指令，agent 心跳将感知并收尾')
    await refresh()
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    stopping.value = false
  }
}

const { start, stop: stopPolling } = usePolling(refresh, 5000)
let clock: number | undefined
onMounted(async () => {
  await refresh()
  if (disposed) return
  start()
  clock = window.setInterval(() => (now.value = Date.now()), 1000)
})
onUnmounted(() => {
  disposed = true
  viewVersion += 1
  stopPolling()
  if (clock) clearInterval(clock)
})
</script>

<style scoped lang="scss">
.tf-link { color: var(--tf-navy-700); text-decoration: none; }
.tf-link:hover { text-decoration: underline; }
.tf-dim { color: var(--tf-ink-500); font-size: 12px; }
.tf-hb-live { color: #2fae8b; }
.tf-hb-stale { color: #c24545; }
.tf-md-meta { display: flex; flex-direction: column; gap: 9px; }
.tf-md-row {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 12.5px;
  span:first-child { color: var(--tf-ink-500); }
}
.tf-md-budget { margin-bottom: 12px; }
.tf-md-budget-head {
  display: flex; justify-content: space-between; font-size: 12px;
  margin-bottom: 4px;
}
.tf-md-approval { border-top: 1px solid var(--tf-line-200); padding-top: 8px; &:first-of-type { border-top: none; } }
.tf-md-child { border-top: 1px solid var(--tf-line-200); padding: 8px 0; &:first-of-type { border-top: none; } }
.tf-md-child .tf-rs { display: flex; align-items: center; gap: 10px; }
.tf-md-child-goal { margin-top: 5px; font-size: 12px; color: var(--tf-ink-900); }
.tf-md-evidence {
  margin-top: 6px; font-size: 12px; color: var(--tf-ink-900);
  white-space: pre-wrap; word-break: break-word; max-height: 180px; overflow: auto;
}
.tf-md-json {
  background: #fafcfe; border-radius: 6px; padding: 8px 10px; margin: 6px 0 0;
  max-height: 260px; overflow: auto; line-height: 1.5; font-size: 11.5px;
}
.tf-md-empty { font-size: 13px; color: #a5aeb8; padding: 8px 0; }
.tf-md-attempt { border-top: 1px solid var(--tf-line-200); padding: 10px 0; }
.tf-md-attempt-heading { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; }
.tf-md-attempt-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 14px; margin-top: 8px; font-size: 12px; overflow-wrap: anywhere; }
.tf-md-attempt-note { color: var(--tf-ink-500); font-size: 12px; line-height: 1.6; margin: 8px 0; }
@media (max-width: 600px) { .tf-md-attempt-facts { grid-template-columns: minmax(0, 1fr); } }
.tf-md-stream { max-height: 640px; overflow: auto; }
.tf-md-ev {
  padding: 6px 4px; border-bottom: 1px solid #f0f3f7; cursor: pointer;
  &:hover { background: #f7fafc; }
  &:last-child { border-bottom: none; }
}
.tf-md-ev-line { display: flex; align-items: center; gap: 10px; font-size: 12.5px; }
.tf-ef-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.tf-md-ev-kind { font-weight: 600; flex-shrink: 0; width: 64px; }
.tf-md-ev-sum {
  flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace; font-size: 11.5px;
}
.tf-md-ev-ago { color: #a5aeb8; flex-shrink: 0; }
.tf-rs { display: flex; align-items: center; gap: 8px; }

.tf-md-attempt-acceptance { display: flex; align-items: center; gap: 10px; font-size: 13px; flex-wrap: wrap; }
.tf-md-attempt-note { color: var(--tf-ink-500); font-size: 12px; line-height: 1.7; margin: 10px 0 0; }
.tf-md-attempt-list { margin-top: 12px; max-height: 620px; overflow-y: auto; }
.tf-md-attempt { border-top: 1px solid var(--tf-line-200); padding: 14px 0; }
.tf-md-attempt-heading { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; }
.tf-md-attempt-facts {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 18px;
  margin: 12px 0; font-size: 12px;
  dt { color: var(--tf-ink-500); margin-bottom: 4px; }
  dd { margin: 0; overflow-wrap: anywhere; line-height: 1.6; }
}
.tf-md-attempt-reason {
  font-size: 12px;
  > span { color: var(--tf-ink-500); }
  p { margin: 4px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
}
.tf-md-attempt-more { margin-top: 10px; }
@media (max-width: 600px) {
  .tf-md-attempt-facts { grid-template-columns: minmax(0, 1fr); }
}
</style>
