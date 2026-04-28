const app = getApp()

Page({
  data: {
    cart: [],
    checkedAll: false,
    totalPrice: 0,
    totalCount: 0,
    restaurant: null,
    loading: false,
    isEmpty: true,
    editable: false
  },

  onLoad: function (options) {
    this.loadCart()
  },

  onShow: function () {
    this.loadCart()
    this.getTabBar().setActive(2)
  },

  loadCart: function () {
    const cart = app.getCart()
    const restaurant = app.globalData.currentRestaurant
    
    this.setData({
      cart,
      restaurant,
      isEmpty: cart.length === 0
    })

    this.calculateTotal()
  },

  calculateTotal: function () {
    const cart = this.data.cart
    const checkedItems = cart.filter(item => item.checked !== false)
    
    const totalPrice = checkedItems.reduce((total, item) => {
      return total + (item.price * item.quantity)
    }, 0)
    
    const totalCount = checkedItems.reduce((total, item) => {
      return total + item.quantity
    }, 0)
    
    const checkedAll = cart.length > 0 && checkedItems.length === cart.length
    
    this.setData({
      totalPrice,
      totalCount,
      checkedAll
    })
  },

  onQuantityChange: function (e) {
    const { id, type } = e.currentTarget.dataset
    const cart = [...this.data.cart]
    const index = cart.findIndex(item => item.id === id)
    
    if (index === -1) return
    
    if (type === 'increase') {
      cart[index].quantity += 1
    } else {
      cart[index].quantity -= 1
      if (cart[index].quantity <= 0) {
        cart.splice(index, 1)
      }
    }
    
    app.setCart(cart)
    this.setData({ cart, isEmpty: cart.length === 0 })
    this.calculateTotal()
  },

  onQuantityInput: function (e) {
    const id = e.currentTarget.dataset.id
    const value = parseInt(e.detail.value) || 1
    const cart = [...this.data.cart]
    const index = cart.findIndex(item => item.id === id)
    
    if (index === -1) return
    
    if (value <= 0) {
      cart.splice(index, 1)
    } else {
      cart[index].quantity = value
    }
    
    app.setCart(cart)
    this.setData({ cart, isEmpty: cart.length === 0 })
    this.calculateTotal()
  },

  onCheckItem: function (e) {
    const id = e.currentTarget.dataset.id
    const cart = [...this.data.cart]
    const index = cart.findIndex(item => item.id === id)
    
    if (index === -1) return
    
    cart[index].checked = !cart[index].checked
    
    app.setCart(cart)
    this.setData({ cart })
    this.calculateTotal()
  },

  onCheckAll: function () {
    const cart = [...this.data.cart]
    const checkedAll = !this.data.checkedAll
    
    cart.forEach(item => {
      item.checked = checkedAll
    })
    
    app.setCart(cart)
    this.setData({ cart, checkedAll })
    this.calculateTotal()
  },

  onDeleteItem: function (e) {
    const id = e.currentTarget.dataset.id
    const cart = [...this.data.cart]
    const index = cart.findIndex(item => item.id === id)
    
    if (index === -1) return
    
    wx.showModal({
      title: '提示',
      content: '确定要删除这个商品吗？',
      success: (res) => {
        if (res.confirm) {
          cart.splice(index, 1)
          app.setCart(cart)
          this.setData({ cart, isEmpty: cart.length === 0 })
          this.calculateTotal()
        }
      }
    })
  },

  onClearCart: function () {
    if (this.data.cart.length === 0) return
    
    wx.showModal({
      title: '提示',
      content: '确定要清空购物车吗？',
      success: (res) => {
        if (res.confirm) {
          app.clearCart()
          this.setData({ cart: [], isEmpty: true })
          this.calculateTotal()
        }
      }
    })
  },

  onEditToggle: function () {
    this.setData({ editable: !this.data.editable })
  },

  onGoCheckout: function () {
    const checkedItems = this.data.cart.filter(item => item.checked !== false)
    
    if (checkedItems.length === 0) {
      app.showToast({ title: '请选择要结算的商品' })
      return
    }
    
    const restaurantId = checkedItems[0].restaurant_id
    const differentRestaurant = checkedItems.some(item => item.restaurant_id !== restaurantId)
    
    if (differentRestaurant) {
      app.showToast({ title: '只能同时结算同一商家的商品' })
      return
    }
    
    if (!app.globalData.token) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    
    wx.navigateTo({ url: '/pages/checkout/checkout' })
  },

  onGoBrowse: function () {
    wx.switchTab({ url: '/pages/index/index' })
  },

  onDishTap: function (e) {
    const dish = e.currentTarget.dataset.dish
    wx.navigateTo({
      url: `/pages/menu/menu?dish_id=${dish.dish_id}&restaurant_id=${dish.restaurant_id}`
    })
  }
})
