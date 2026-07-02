/**
 * 首页 - 时光轴
 * 从本地 Storage 加载记录，按时间轴展示
 * 支持下拉刷新、删除记录
 */

var util = require('../../utils/util.js');

Page({

  data: {
    records: [],
    loading: true,
    isEmpty: false,
    isRefreshing: false,
  },

  onLoad: function () {
    this.loadRecords();
  },

  /**
   * 每次显示时刷新列表（从添加页返回时能看到新记录）
   */
  onShow: function () {
    this.loadRecords();
  },

  /**
   * 下拉刷新
   */
  onPullDownRefresh: function () {
    this.loadRecords(function () {
      wx.stopPullDownRefresh();
    });
  },

  /**
   * 从本地 Storage 加载记录，按时间倒序
   */
  loadRecords: function (callback) {
    var that = this;

    try {
      var records = wx.getStorageSync('records') || [];

      // 格式化每条记录
      records = records.map(function (item) {
        item.formattedTime = util.formatTime(item.createTime);
        item.formattedDate = util.formatDate(item.createTime);
        if (item.content && item.content.length > 100) {
          item.contentPreview = item.content.substring(0, 100) + '...';
        } else {
          item.contentPreview = item.content || '';
        }
        return item;
      });

      that.setData({
        records: records,
        loading: false,
        isEmpty: records.length === 0,
      });
    } catch (e) {
      console.error('[加载] 失败:', e);
      that.setData({
        records: [],
        loading: false,
        isEmpty: true,
      });
    }

    if (callback) callback();
  },

  /**
   * 跳转详情页
   */
  goToDetail: function (e) {
    var id = e.currentTarget.dataset.id;
    wx.navigateTo({ url: '/pages/detail/detail?id=' + id });
  },

  /**
   * 跳转添加页
   */
  goToAdd: function () {
    wx.switchTab({ url: '/pages/add/add' });
  },

  /**
   * 删除记录
   */
  deleteRecord: function (e) {
    var that = this;
    var recordId = e.currentTarget.dataset.id;
    var index = e.currentTarget.dataset.index;

    wx.showModal({
      title: '确认删除',
      content: '删除后无法恢复，确定吗？',
      confirmColor: '#FF6B81',
      success: function (res) {
        if (res.confirm) {
          that.performDelete(recordId, index);
        }
      }
    });
  },

  /**
   * 执行删除
   */
  performDelete: function (recordId, index) {
    try {
      var records = wx.getStorageSync('records') || [];
      var record = records[index];

      // 删除关联的本地照片文件
      if (record && record.photos && record.photos.length > 0) {
        var fs = wx.getFileSystemManager();
        record.photos.forEach(function (path) {
          try {
            fs.unlinkSync(path);
          } catch (e) {
            // 文件可能已不存在
          }
        });
      }

      // 从列表中移除
      records.splice(index, 1);
      wx.setStorageSync('records', records);

      this.setData({
        records: records,
        isEmpty: records.length === 0,
      });

      wx.showToast({ title: '已删除', icon: 'success' });
    } catch (e) {
      console.error('[删除] 失败:', e);
      wx.showToast({ title: '删除失败', icon: 'none' });
    }
  },

  onShareAppMessage: function () {
    return {
      title: '我们的时光 - 情侣生活记录',
      path: '/pages/index/index',
    };
  },

});
