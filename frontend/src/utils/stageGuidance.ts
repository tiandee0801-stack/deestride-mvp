// 单一来源：阶段训练指导内容
//
// 用途：
// - DashboardView 的"今日任务"卡片
// - 后续阶段（Phase 2）会把 TrainingGuidanceView 的内联 guidanceMap 也切换到这里
//   暂时保持两份内容一致，Phase 2 完成后 TrainingGuidance 只读取此文件，避免重复。
//
// 不引入新业务字段、不持久化、不调用接口。

export type Stage = 'protect' | 'recover' | 'strengthen' | 'return'

export interface StageGuidance {
  label: string
  labelEn: string
  description: string
  goals: string[]
  trainings: string[]
  cautions: string[]
  nextStageCriteria: string[]
}

export const stageGuidance: Record<Stage, StageGuidance> = {
  protect: {
    label: '保护期',
    labelEn: 'PROTECT',
    description: '当前以休息和消肿为主，避免负重活动。',
    goals: [
      '减轻肿胀和疼痛',
      '保护受伤组织，避免二次伤害',
      '维持周边肌肉的基础活动'
    ],
    trainings: [
      '冰敷：每次 15-20 分钟，每天 3-4 次',
      '抬高患肢：休息时高于心脏位置',
      '脚趾活动：每组 10 次，每天 3 组',
      '上肢和健侧下肢的轻度活动'
    ],
    cautions: [
      '禁止患侧负重行走',
      '避免长时间下垂患肢',
      '疼痛评分 ≥ 7 分时建议暂停训练并联系教练'
    ],
    nextStageCriteria: [
      '肿胀基本消退',
      '静息时疼痛评分 ≤ 3 分',
      '可以无痛进行轻度关节活动'
    ]
  },
  recover: {
    label: '恢复期',
    labelEn: 'RECOVER',
    description: '当前逐步恢复关节活动度和基础力量。',
    goals: ['逐步恢复关节活动度', '重建基础力量', '恢复日常行走能力'],
    trainings: [
      '单脚站立：每组 30 秒，每天 3 组',
      '提踵练习：每组 15 次，每天 3 组',
      '踝关节活动度训练：上下、左右各 10 次',
      '平衡垫站立：每次 30 秒，循序渐进'
    ],
    cautions: [
      '训练时疼痛 > 5 分建议暂停当前组',
      '避免跳跃、急停、变向动作',
      '训练后如出现肿胀加重，请减少训练量'
    ],
    nextStageCriteria: [
      '能无痛单脚站立 30 秒',
      '能完成单脚提踵 15 次以上',
      '日常行走无明显不适'
    ]
  },
  strengthen: {
    label: '强化期',
    labelEn: 'STRENGTHEN',
    description: '当前提升本体感觉和运动能力。',
    goals: ['提升本体感觉', '增强爆发力和稳定性', '为重返运动做准备'],
    trainings: [
      '原地小跳：每组 20 次，每天 3 组',
      '侧向移动训练：左右各 10 次',
      '敏捷梯训练：循序渐进',
      '专项动作模拟（轻强度）'
    ],
    cautions: [
      '训练前充分热身',
      '运动中如有不稳感请暂停',
      '建议穿戴护踝'
    ],
    nextStageCriteria: [
      '能无痛完成连续单脚跳跃',
      '侧向移动无不稳感',
      '专项动作可正常完成'
    ]
  },
  return: {
    label: '重返期',
    labelEn: 'RETURN',
    description: '当前进行专项训练，准备重返运动。',
    goals: ['逐步恢复完整训练强度', '完成专项技术动作', '安全重返赛场'],
    trainings: [
      '专项技术训练（中强度起步）',
      '对抗性练习（循序渐进）',
      '全场比赛模拟（限时）',
      '维持力量和平衡训练'
    ],
    cautions: [
      '比赛或对抗前充分热身',
      '注意训练后恢复，避免过度疲劳',
      '出现疼痛或不稳感请回归上一阶段'
    ],
    nextStageCriteria: [
      '已可完成完整训练任务',
      '近 4 周无疼痛复发',
      '通过教练的最终评估'
    ]
  }
}

export function getStageGuidance(stage: Stage): StageGuidance {
  return stageGuidance[stage] ?? stageGuidance.recover
}

export function getTodayTopTrainings(stage: Stage, count = 2): string[] {
  return getStageGuidance(stage).trainings.slice(0, count)
}
