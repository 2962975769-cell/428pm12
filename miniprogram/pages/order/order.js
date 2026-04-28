const app = getApp()

Page({
  data: {
    tabs: [
      { key: 'all', name: '全部', status: null },
      { key: 'pending', name: '待处理', status: ['pending', 'paid'] },
      { key: 'processing', name: '进行中', status: ['confirmed', 'preparing', 'ready', 'delivering'] },
      { key: 'completed', name: '已完成', status: ['completed'] },
      { key: 'cancelled', name: '已取消', status: ['cancelled', 'refunded'] }
    ],
    activeTab: 0,
    orders: [],
    loading: false,
    refreshing: false,
    hasMore: true,
    page: 1,
    pageSize: 20
  },

  onLoad: function (options) {
    if (options.tab) {
      const tabIndex = this.data.tabs.findIndex(t => t.key === options.tab)
      if (tabIndex >= 0) {
        this.setData({ activeTab: tabIndex })
      }
    }
    this.loadOrders()
  },

  onShow: function () {
    this.getTabBar().setActive(3)
    this.setData({ page: 1, orders: [], hasMore: true })
    this.loadOrders()
  },

  onRefresh: function () {
    this.setData({ 
      refreshing: true, 
      page: 1, 
      orders: [], 
      hasMore: true 
    })
    this.loadOrders().then(() => {
      this.setData({ refreshing: false })
    })
  },

  onLoadMore: function () {
    if (this.data.loading || !this.data.hasMore) return
    this.loadOrders()
  },

  onTabChange: function (e) {
    const index = e.currentTarget.dataset.index
    this.setData({ 
      activeTab: index, 
      page: 1, 
      orders: [], 
      hasMore: true 
    })
    this.loadOrders()
  },

  loadOrders: async function () {
    if (this.data.loading) return
    
    this.setData({ loading: true })
    
    const tab = this.data.tabs[this.data.activeTab]
    const statusFilter = tab.status ? { status__in: tab.status.join(',') } : {}
    
    try {
      const res = await app.request({
        url: '/orders/my-orders/',
        method: 'GET',
        data: {
          ...statusFilter,
          page: this.data.page,
          page_size: this.data.pageSize
        }
      })
      
      const newOrders = res.results || []
      const hasMore = newOrders.length >= this.data.pageSize
      
      this.setData({
        orders: this.data.page === 1 ? newOrders : [...this.data.orders, ...newOrders],
        hasMore,
        page: this.data.page + 1
      })
    } catch (err) {
      console.error('加载订单失败', err)
      this.setData({
        orders: this.getMockOrders()
      })
    } finally {
      this.setData({ loading: false })
    }
  },

  getMockOrders: function () {
    const now = new Date()
    return [
      {
        id: 1,
        order_no: 'ORD20240428120001',
        restaurant: { id: 1, name: '老北京烤鸭店', logo: '' },
        status: 'delivering',
        status_display: '配送中',
        total_amount: 128.00,
        paid_amount: 118.00,
        created_at: now.toISOString(),
        items: [
          { id: 1, dish_name: '招牌烤鸭', quantity: 1, unit_price: 88, image: '' },
          { id: 2, dish_name: '春饼套餐', quantity: 1, unit_price: 40, image: '' }
        ],
        estimated_delivery_time: 30
      },
      {
        id: 2,
        order_no: 'ORD20240428103002',
        restaurant: { id: 2, name: '川味小馆', logo: '' },
        status: 'completed',
        status_display: '已完成',
        total_amount: 68.00,
        paid_amount: 58.00,
        created_at: new Date(now.getTime() - 86400000).toISOString(),
        items: [
          { id: 3, dish_name: '麻辣香锅', quantity: 1, unit_price: 58, image: '' },
          { id: 4, dish_name: '米饭', quantity: 2, unit_price: 5, image: '' }
        ],
        is_rated: false
      },
      {
        id: 3,
        order_no: 'ORD20240427184503',
        restaurant: { id: 3, name: '日式料理·樱花', logo: '' },
        status: 'cancelled',
        status_display: '已取消',
        total_amount: 156.00,
        paid_amount: 0,
        created_at: new Date(now.getTime() - 86400000 * 2).toISOString(),
        items: [
          { id: 5, dish_name: '三文鱼刺身', quantity: 1, unit_price: 78, image: '' },
          { id: 6, dish_name: '寿司拼盘', quantity: 1, unit_price: 78, image: '' }
        ],
        cancel_reason: '用户主动取消'
      }
    ]
  },

  onOrderTap: function (e) {
    const order = e.currentTarget.dataset.order
    wx.navigateTo({
      url: `/pages/order-detail/order-detail?id=${order.id}`
    })
  },

  onCancelOrder: function (e) {
    const order = e.currentTarget.dataset.order
    
    wx.showModal({
      title: '提示',
      content: '确定要取消这个订单吗？',
      success: (res) => {
        if (res.confirm) {
          this.doCancelOrder(order)
        }
      }
    })
  },

  doCancelOrder: async function (order) {
    try {
      await app.request({
        url: `/orders/${order.id}/cancel/`,
        method: 'POST'
      })
      
      app.showToast({ title: '订单已取消', icon: 'success' })
      
      const orders = this.data.orders.map(o => {
        if (o.id === order.id) {
          return { ...o, status: 'cancelled', status_display: '已取消' }
        }
        return o
      })
      
      this.setData({ orders })
    } catch (err) {
      app.showToast({ title: err.message || '取消失败' })
    }
  },

  onPayOrder: function (e) {
    const order = e.currentTarget.dataset.order
    wx.navigateTo({
      url: `/pages/payment/payment?order_id=${order.id}&amount=${order.payable_amount}`
    })
  },

  onConfirmReceive: function (e) {
    const order = e.currentTarget.dataset.order
    
    wx.showModal({
      title: '确认收货',
      content: '确认已收到商品？',
      success: (res) => {
        if (res.confirm) {
          this.doConfirmReceive(order)
        }
      }
    })
  },

  doConfirmReceive: async function (order) {
    try {
      await app.request({
        url: `/orders/${order.id}/complete/`,
        method: 'POST'
      })
      
      app.showToast({ title: '确认成功', icon: 'success' })
      
      const orders = this.data.orders.map(o => {
        if (o.id === order.id) {
          return { ...o, status: 'completed', status_display: '已完成' }
        }
        return o
      })
      
      this.setData({ orders })
    } catch (err) {
      app.showToast({ title: err.message || '操作失败' })
    }
  },

  onReviewOrder: function (e) {
    const order = e.currentTarget.dataset.order
    wx.navigateTo({
      url: `/pages/review-edit/review-edit?order_id=${order.id}`
    })
  },

  onContactMerchant: function (e) {
    const order = e.currentTarget.dataset.order
    wx.makePhoneCall({
      phoneNumber: '400-123-4567'
    })
  },

  onReorder: function (e) {
    const order = e.currentTarget.dataset.order
    
    app.clearCart()
    
    order.items.forEach(item => {
      app.addToCart({
        dish_id: item.dish_id,
        restaurant_id: order.restaurant.id,
        name: item.dish_name,
        image: item.image,
        price: item.unit_price,
        quantity: item.quantity
      })
    })
    
    app.globalData.currentRestaurant = order.restaurant
    
    wx.switchTab({ url: '/pages/cart/cart' })
  },

  getStatusColor: function (status) {
    const colors = {
      'pending': '#FAAD14',
      'paid': '#FAAD14',
      'confirmed': '#1890FF',
      'preparing': '#1890FF',
      'ready': '#FAAD14',
      'delivering': '#1890FF',
      'completed': '#52C41A',
      'cancelled': '#999999',
      'refunded': '#999999'
    }
    return colors[status] || '#999999'
  },

  getStatusActions: function (order) {
    const actions = []
    
    switch (order.status) {
      case 'pending':
        actions.push({ key: 'pay', label: '去支付', type: 'primary' })
        actions.push({ key: 'cancel', label: '取消订单', type: 'default' })
        break
      case 'paid':
      case 'confirmed':
      case 'preparing':
      case 'ready':
      case 'delivering':
        actions.push({ key: 'contact', label: '联系商家', type: 'default' })
        if (order.status === 'delivering') {
          actions.push({ key: 'confirm', label: '确认收货', type: 'primary' })
        }
        break
      case 'completed':
        if (!order.is_rated) {
          actions.push({ key: 'review', label: '去评价', type: 'primary' })
        }
        actions.push({ key: 'reorder', label: '再来一单', type: 'default' })
        break
      case 'cancelled':
        actions.push({ key: 'reorder', label: '再来一单', type: 'primary' })
        break
    }
    
    return actions
  }
})
