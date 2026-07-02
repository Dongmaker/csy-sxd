/**
 * 云函数 - getRecordDetail
 * 功能：根据记录ID获取单条记录的完整详情
 *
 * 入参：
 *   recordId: 记录ID
 *
 * 返回：
 *   完整的记录对象，包含所有字段
 */
const cloud = require('wx-server-sdk');

cloud.init({
  env: cloud.DYNAMIC_CURRENT_ENV,
});

const db = cloud.database();

exports.main = async (event, context) => {
  const recordId = event.recordId;

  // 参数校验
  if (!recordId) {
    return {
      success: false,
      error: '缺少 recordId 参数',
      data: null,
    };
  }

  try {
    // 根据ID查询单条记录
    const result = await db.collection('records').doc(recordId).get();

    if (result.data) {
      console.log('[getRecordDetail] 查询成功: ', recordId);
      return {
        success: true,
        data: result.data,
      };
    } else {
      return {
        success: false,
        error: '记录不存在',
        data: null,
      };
    }
  } catch (err) {
    console.error('[getRecordDetail] 查询失败: ', err);
    return {
      success: false,
      error: err.message,
      data: null,
    };
  }
};
