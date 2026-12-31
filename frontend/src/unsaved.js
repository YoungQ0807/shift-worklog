import { confirmBox } from './confirm'

let asking = false
/** 有没保存的内容时先问一句；返回 true = 不保存，关闭。光标停在「继续填写」，按回车、Esc、× 都不会关 */
export async function confirmLeave(t) {
  if (asking) return false
  asking = true
  try {
    await confirmBox(t('guard.leave'), t('guard.leaveTitle'), {
      type: 'warning', danger: false, confirmButtonText: t('guard.stay'), cancelButtonText: t('guard.discard'),
      distinguishCancelAndClose: true, closeOnClickModal: false,
    })
    return false
  } catch (action) { return action === 'cancel' }
  finally { asking = false }
}
