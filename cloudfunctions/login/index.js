/**
 * 云函数 - login
 * 功能：获取用户 openid，用于标识用户身份
 *
 * 这是微信云开发的标准登录云函数
 * 调用后会返回当前用户的唯一标识 openid
 */
const cloud = require('wx-server-sdk');

cloud.init({
  env: cloud.DYNAMIC_CURRENT_ENV,
});

exports.main = async (event, context) => {
  // 获取微信调用上下文
  // wxContext 包含 OPENID、APPID、UNIONID 等信息
  const wxContext = cloud.getWXContext();

  return {
    openid: wxContext.OPENID,       // 用户在当前小程序的唯一标识
    appid: wxContext.APPID,         // 小程序 AppID
    unionid: wxContext.UNIONID,     // 用户在开放平台的唯一标识（需绑定开放平台）
  };
};
