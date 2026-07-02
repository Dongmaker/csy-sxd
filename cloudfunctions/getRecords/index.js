/**
 * 云函数 - getRecords
 * 功能：分页获取记录列表，按创建时间倒序排列
 *
 * 入参：
 *   page: 页码（从1开始）
 *   pageSize: 每页条数（默认10）
 *
 * 返回：
 *   data: 记录数组
 *   total: 总条数
 *   page: 当前页码
 *   pageSize: 每页条数
 */
const cloud = require('wx-server-sdk');

// 初始化云开发
cloud.init({
  env: cloud.DYNAMIC_CURRENT_ENV,  // 使用当前环境
});

// 获取数据库引用
const db = cloud.database();
const _ = db.command;

exports.main = async (event, context) => {
  // 获取参数，设置默认值
  const page = event.page || 1;
  const pageSize = event.pageSize || 10;

  try {
    // 查询记录总数
    const countResult = await db.collection('records').count();
    const total = countResult.total;

    // 分页查询
    // - 按 createTime 降序排列（最新的在前面）
    // - skip 计算偏移量
    // - limit 限制返回条数
    const result = await db.collection('records')
      .orderBy('createTime', 'desc')   // 按创建时间倒序
      .skip((page - 1) * pageSize)     // 跳过的条数
      .limit(pageSize)                 // 返回条数
      .get();

    return {
      success: true,
      data: result.data,    // 记录列表
      total: total,         // 总条数
      page: page,           // 当前页码
      pageSize: pageSize,   // 每页条数
    };
  } catch (err) {
    console.error('[getRecords] 查询失败: ', err);
    return {
      success: false,
      error: err.message,
      data: [],
      total: 0,
    };
  }
};
