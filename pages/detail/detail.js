/**
 * 记录详情页
 * 查看完整记录、全屏浏览照片、删除记录
 */

var util = require('../../utils/util.js');

Page({

  data: {
    recordId: '',
    record: null,
    loading: true,
    editingDate: false,
    editDate: '',
    editTime: '',
  },

  onLoad: function (options) {
    if (options.id) {
      this.setData({ recordId: options.id });
      this.loadRecord(options.id);
    } else {
      wx.showToast({ title: '记录不存在', icon: 'none' });
      setTimeout(function () { wx.navigateBack(); }, 1500);
    }
  },

  /**
   * 从本地 Storage 查找记录
   */
  loadRecord: function (recordId) {
    var that = this;

    try {
      var records = wx.getStorageSync('records') || [];
      var record = null;

      for (var i = 0; i < records.length; i++) {
        if (records[i]._id === recordId) {
          record = records[i];
          break;
        }
      }

      if (record) {
        record.formattedTime = util.formatTime(record.createTime);
        record.formattedDate = util.formatDate(record.createTime);
        var d = new Date(record.createTime);
        that.setData({
          record: record,
          loading: false,
          editDate: d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()),
          editTime: pad(d.getHours()) + ':' + pad(d.getMinutes()),
        });
      } else {
        that.setData({ record: null, loading: false });
        wx.showToast({ title: '记录不存在', icon: 'none' });
      }
    } catch (e) {
      console.error('[详情] 加载失败:', e);
      that.setData({ record: null, loading: false });
    }
  },

  /**
   * 预览照片
   */
  previewPhoto: function (e) {
    var index = e.currentTarget.dataset.index;
    var photos = this.data.record.photos;
    if (!photos || photos.length === 0) return;
    wx.previewImage({ current: photos[index], urls: photos });
  },

  /**
   * 删除记录
   */
  deleteRecord: function () {
    var that = this;
    wx.showModal({
      title: '确认删除',
      content: '删除后无法恢复，确定吗？',
      confirmColor: '#FF6B81',
      success: function (res) {
        if (res.confirm) {
          that.performDelete();
        }
      }
    });
  },

  performDelete: function () {
    var that = this;
    var recordId = this.data.recordId;

    try {
      var records = wx.getStorageSync('records') || [];
      var targetIndex = -1;

      for (var i = 0; i < records.length; i++) {
        if (records[i]._id === recordId) {
          targetIndex = i;
          break;
        }
      }

      if (targetIndex === -1) {
        wx.showToast({ title: '记录不存在', icon: 'none' });
        return;
      }

      // 删除关联的本地照片
      var photos = records[targetIndex].photos || [];
      if (photos.length > 0) {
        var fs = wx.getFileSystemManager();
        photos.forEach(function (path) {
          try { fs.unlinkSync(path); } catch (e) {}
        });
      }

      // 删除记录
      records.splice(targetIndex, 1);
      wx.setStorageSync('records', records);

      wx.showToast({ title: '已删除', icon: 'success' });
      setTimeout(function () { wx.navigateBack(); }, 1200);
    } catch (e) {
      console.error('[删除] 失败:', e);
      wx.showToast({ title: '删除失败', icon: 'none' });
    }
  },

  /**
   * 复制留言
   */
  copyContent: function () {
    if (!this.data.record || !this.data.record.content) {
      wx.showToast({ title: '没有可复制的内容', icon: 'none' });
      return;
    }
    wx.setClipboardData({
      data: this.data.record.content,
      success: function () {
        wx.showToast({ title: '已复制', icon: 'success' });
      }
    });
  },

  /**
   * 切换日期编辑模式
   */
  onToggleDateEdit: function () {
    var isEditing = !this.data.editingDate;
    if (!isEditing) {
      // 取消编辑，恢复原值
      var d = new Date(this.data.record.createTime);
      this.setData({
        editingDate: false,
        editDate: d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()),
        editTime: pad(d.getHours()) + ':' + pad(d.getMinutes()),
      });
    } else {
      this.setData({ editingDate: true });
    }
  },

  onEditDateChange: function (e) {
    this.setData({ editDate: e.detail.value });
  },

  onEditTimeChange: function (e) {
    this.setData({ editTime: e.detail.value });
  },

  /**
   * 保存日期修改
   */
  onSaveDate: function () {
    var that = this;
    var newTimestamp = new Date(this.data.editDate + 'T' + this.data.editTime + ':00').getTime();

    try {
      var records = wx.getStorageSync('records') || [];
      for (var i = 0; i < records.length; i++) {
        if (records[i]._id === this.data.recordId) {
          records[i].createTime = newTimestamp;
          break;
        }
      }
      wx.setStorageSync('records', records);

      // 更新当前页面显示
      var record = this.data.record;
      record.createTime = newTimestamp;
      record.formattedTime = util.formatTime(newTimestamp);
      record.formattedDate = util.formatDate(newTimestamp);
      this.setData({ record: record, editingDate: false });

      wx.showToast({ title: '日期已更新', icon: 'success' });
    } catch (e) {
      console.error('[更新日期] 失败:', e);
      wx.showToast({ title: '更新失败', icon: 'none' });
    }
  },

  onShareAppMessage: function () {
    var record = this.data.record;
    return {
      title: record ? '我们的时光 - ' + (record.content || '').substring(0, 30) : '我们的时光',
      path: '/pages/detail/detail?id=' + this.data.recordId,
    };
  },

});

function pad(n) {
  return n < 10 ? '0' + n : '' + n;
}
