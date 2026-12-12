/** 任务状态轮询：2s 间隔，指数退避至 10s；页面隐藏时暂停（7.3）。 */
import type { TaskView } from '../api/types'
import { request } from '../api/request'

export function pollTask(
  taskId: string,
  onUpdate: (task: TaskView) => void,
  isDone: (task: TaskView) => boolean
): { stop: () => void } {
  let stopped = false
  let delay = 2000
  let timer: ReturnType<typeof setTimeout> | null = null

  const tick = async () => {
    if (stopped) return
    if (uni.$aiPageHidden === true) {
      timer = setTimeout(tick, 1000)
      return
    }
    try {
      const task = await request<TaskView>({ url: `/tasks/${taskId}` })
      onUpdate(task)
      if (isDone(task)) return
      delay = Math.min(delay * 1.5, 10000)
    } catch {
      delay = Math.min(delay * 1.5, 10000)
    }
    timer = setTimeout(tick, delay)
  }
  tick()

  return {
    stop() {
      stopped = true
      if (timer) clearTimeout(timer)
    }
  }
}
