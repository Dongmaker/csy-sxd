/**
 * 云函数 - deleteRecord
 * 功能：删除指定记录及其关联的云存储照片
 *
 * 入参：
 *   recordId: 要删除的记录ID
 *
 * 返回：
 *   删除结果
 *
 * 注意：
 *   - 会先查询记录获取关联的照片文件ID
 *   - 然后删除云存储中的照片
 *   - 最后删除数据库中的记录
 */
const cloud = require('wx-server-sdk');

cloud.init({
  env: cloud.DYNAMIC_CURRENT_ENV,
});

const db = cloud.database();

exports.main = async (event, context) => {
  const recordId = event.recordId;
  const wxContext = cloud.getWXContext();

  if (!recordId) {
    return {
      success: false,
      error: '缺少 recordId 参数',
    };
  }

  try {
    // ========== 1. 先查询记录，获取照片文件ID ==========
    const record = await db.collection('records').doc(recordId).get();

    if (!record.data) {
      return {
        success: false,
        error: '记录不存在',
      };
    }

    // 权限校验：只有创建者可以删除（可选，根据需求决定是否开启）
    // if (record.data._openid !== wxContext.OPENID) {
    //   return { success: false, error: '无权删除此记录' };
    // }

    // ========== 2. 删除关联的云存储文件 ==========
    const photos = record.data.photos || [];
    if (photos.length > 0) {
      console.log('[deleteRecord] 删除关联照片: ', photos.length, '张');
      try {
        await cloud.deleteFile({
          fileList: photos,
        });
        console.log('[deleteRecord] 照片删除成功');
      } catch (fileErr) {
        // 照片删除失败不阻止记录删除（可能文件已被清理）
        console.warn('[deleteRecord] 照片删除失败（记录仍会删除）: ', fileErr);
      }
    }

    // ========== 3. 删除数据库记录 ==========
    await db.collection('records').doc(recordId).remove();

    console.log('[deleteRecord] 删除成功: ', recordId);

    return {
      success: true,
      message: '记录已删除',
    };
  } catch (err) {
    console.error('[deleteRecord] 删除失败: ', err);
    return {
      success: false,
      error: err.message,
    };
  }
};
