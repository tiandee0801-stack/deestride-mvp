import type { Camp } from '@/api/camps'

export const campNames: Record<Camp, string> = {
  foundation: '脚踝运动复训基础营',
  rebuild: '脚踝运动能力重建营',
  return_to_sport: '脚踝全周期重返运动私人陪跑'
}

interface CampPreview {
  id: Camp
  intro: string
  audience: string
  enrollment: string
  lessons: string[]
  learningTools?: { label: string; items: string[] }
  task: string
  taskContext: string
  feedbackFocus: string
  review: string
  report: string
}

export const campPreviews: CampPreview[] = [
  {
    id: 'foundation',
    intro: '围绕日常活动和基础复训安排学习、任务和复测。',
    audience: '希望恢复日常活动并开始系统记录的学员。',
    enrollment: '所有学员都从这里开始。登录后提交筛查，依据筛查结果学习或进行获准的训练。',
    lessons: ['入营筛查与训练许可', '基础活动和步态记录', '阶段复测与下一步'],
    learningTools: {
      label: '五张学员表',
      items: ['入营筛查', '每日训练反应', '基础能力', '步态观察', '结营阶段复测']
    },
    task: '基础活动观察',
    taskContext: '训练卡展示教练确认的活动范围和需要记录的观察点。',
    feedbackFocus: '记录训练过程中及之后的日常活动感受。',
    review: '教练核对筛查、活动记录及次日反馈后给出基础营阶段意见。',
    report: '显示当前阶段、复测记录、教练意见和下一步。'
  },
  {
    id: 'rebuild',
    intro: '按能力阶段组织课程，逐步记录力量、控制与基础跑跳表现。',
    audience: '已通过基础营，有力量、控制或基础跑跳重建需求的学员。',
    enrollment: '基础营经教练确认通过后，可按训练需要申请开通。',
    lessons: ['承重使用', '足踝力量', '单脚控制', '下肢协同', '基础跑跳'],
    learningTools: {
      label: '阶段卡',
      items: ['当前能力与限制', '训练反馈与待补项', '教练意见与下一模块']
    },
    task: '单脚控制观察',
    taskContext: '训练卡展示所处模块、适用限制及本次需要教练观察的内容。',
    feedbackFocus: '记录动作控制感受、训练后的变化及次日反应。',
    review: '教练按能力阶段核对训练记录；需要时查看本人授权的视频作业。',
    report: '显示当前模块表现、需补充的信息和待教练确认的阶段意见。'
  },
  {
    id: 'return_to_sport',
    intro: '结合个人运动目标和实际训练条件，安排专项准备及定期复核。',
    audience: '已通过基础营，有明确目标运动且经教练评估适合专项准备的学员。',
    enrollment: '基础营经教练确认通过后可直接申请，由教练评估开通。',
    lessons: ['个人运动目标与起点', '专项准备任务与记录', '阶段回顾与后续安排'],
    task: '专项准备情况记录',
    taskContext: '训练卡展示教练与学员确认的目标场景、已安排任务和注意事项。',
    feedbackFocus: '记录目标运动相关活动中的感受及后续反应。',
    review: '教练结合个人目标、已授权的作业和四时点反馈进行复核。',
    report: '显示目标进度、教练意见和下一次沟通事项。'
  }
]
