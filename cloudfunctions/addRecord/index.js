/**
 * 云函数 - addRecord
 * 功能：添加一条生活记录到云数据库
 *
 * 入参：
 *   content: 留言内容
 *   photos: 照片云文件ID数组
 *   photoCount: 照片数量
 *   createTime: 创建时间戳
 *
 * 返回：
 *   新创建的记录对象
 */
const cloud = require('wx-server-sdk');

cloud.init({
  env: cloud.DYNAMIC_CURRENT_ENV,
});

const db = cloud.database();

exports.main = async (event, context) => {
  // 获取微信上下文（可选，用于记录创建者）
  const wxContext = cloud.getWXContext();

  // 构建记录数据对象
  const record = {
    // 基本内容
    content: event.content || '',
    photos: event.photos || [],         // 云存储文件ID列表
    photoCount: event.photoCount || 0,

    // 时间相关
    createTime: event.createTime || Date.now(),
    updateTime: Date.now(),

    // 用户相关（通过云函数获取openid）
    _openid: wxContext.OPENID,          // 记录创建者的openid（用于权限控制）
  };

  try {
    // 插入数据库
    const result = await db.collection('records').add({
      data: record,
    });

    console.log('[addRecord] 新增成功，记录ID: ', result._id);

    return {
      success: true,
      data: {
        _id: result._id,      // 新创建记录的ID
        ...record,            // 展开记录内容
      },
    };
  } catch (err) {
    console.error('[addRecord] 新增失败: ', err);
    return {
      success: false,
      error: err.message,
    };
  }
};
