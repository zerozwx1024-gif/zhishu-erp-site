import { ElMessage } from "element-plus";

export const LOCAL_PREFERENCE_WRITE_WARNING =
  "本地设置保存失败，当前设置仅在本次打开期间有效。请检查浏览器存储权限或可用空间。";

export function reportLocalPreferenceWriteFailure() {
  ElMessage.warning({
    message: LOCAL_PREFERENCE_WRITE_WARNING,
    grouping: true,
  });
}
