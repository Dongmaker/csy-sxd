/**
 * 工具函数库
 * 提供日期格式化等通用功能
 */

/**
 * 格式化时间戳为可读时间
 * @param {number} timestamp - 毫秒时间戳
 * @returns {object} 包含多种格式的时间对象
 */
function formatTime(timestamp) {
  var date = new Date(timestamp);
  var year = date.getFullYear();
  var month = date.getMonth() + 1;
  var day = date.getDate();
  var hour = date.getHours();
  var minute = date.getMinutes();

  return {
    // 完整时间 "2024年1月15日 14:30"
    full: year + '年' + month + '月' + day + '日 ' + pad(hour) + ':' + pad(minute),

    // 短时间 "14:30"
    short: pad(hour) + ':' + pad(minute),

    // 各部分分别返回
    year: year,
    month: month,
    day: day,
    hour: pad(hour),
    minute: pad(minute),
  };
}

/**
 * 格式化时间戳为日期对象
 * @param {number} timestamp - 毫秒时间戳
 * @returns {object} 包含日期各部分的对象
 */
function formatDate(timestamp) {
  var date = new Date(timestamp);
  var weekdays = ['日', '一', '二', '三', '四', '五', '六'];

  return {
    year: date.getFullYear(),
    month: date.getMonth() + 1,
    day: date.getDate(),
    weekday: '星期' + weekdays[date.getDay()],
  };
}

/**
 * 数字补零
 * @param {number} n - 数字
 * @returns {string} 补零后的字符串
 */
function pad(n) {
  return n < 10 ? '0' + n : '' + n;
}

/**
 * 生成唯一ID
 * @returns {string} 随机字符串ID
 */
function generateId() {
  return Date.now().toString(36) + Math.random().toString(36).substr(2, 8);
}

module.exports = {
  formatTime: formatTime,
  formatDate: formatDate,
  generateId: generateId,
};
