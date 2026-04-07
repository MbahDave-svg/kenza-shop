function getCart() {
    return JSON.parse(localStorage.getItem("kenza_cart")) || [];
}

function saveCart(cart) {
    localStorage.setItem("kenza_cart", JSON.stringify(cart));
}

function updateCartCount() {
    const cart = getCart();
    let totalQty = 0;

    cart.forEach(item => {
        totalQty += item.quantity;
    });

    const cartCount = document.getElementById("cartCount");
    if (cartCount) {
        cartCount.textContent = totalQty;
    }
}

function addToCartWithQty(productId, name, price, stock) {
    const qtyInput = document.getElementById(`qty_${productId}`);
    let selectedQty = parseInt(qtyInput.value);

    if (isNaN(selectedQty) || selectedQty < 1) {
        alert("Please enter a valid quantity.");
        return;
    }

    if (selectedQty > stock) {
        alert("Selected quantity is greater than available stock.");
        return;
    }

    const cart = getCart();
    const existingItem = cart.find(item => item.product_id === productId);

    if (existingItem) {
        if ((existingItem.quantity + selectedQty) > stock) {
            alert("Total quantity in cart exceeds available stock.");
            return;
        }
        existingItem.quantity += selectedQty;
    } else {
        cart.push({
            product_id: productId,
            name: name,
            price: price,
            quantity: selectedQty,
            stock: stock
        });
    }

    saveCart(cart);
    updateCartCount();
    alert(name + " added to cart");
    qtyInput.value = 1;
}

function displayCart() {
    const cartItemsDiv = document.getElementById("cartItems");
    const cartTotal = document.getElementById("cartTotal");

    if (!cartItemsDiv || !cartTotal) return;

    const cart = getCart();

    if (cart.length === 0) {
        cartItemsDiv.innerHTML = "<p>Your cart is empty.</p>";
        cartTotal.textContent = "Total: 0 FCFA";
        return;
    }

    let total = 0;
    cartItemsDiv.innerHTML = "";

    cart.forEach((item, index) => {
        const subtotal = item.price * item.quantity;
        total += subtotal;

        cartItemsDiv.innerHTML += `
            <div class="cart-row">
                <div>
                    <h3>${item.name}</h3>
                    <p>Price: ${item.price} FCFA</p>
                    <p>Quantity: ${item.quantity}</p>
                    <p>Subtotal: ${subtotal} FCFA</p>
                </div>
                <div>
                    <button class="remove-btn" onclick="removeFromCart(${index})">Remove</button>
                </div>
            </div>
        `;
    });

    cartTotal.textContent = `Total: ${total} FCFA`;
}

function removeFromCart(index) {
    const cart = getCart();
    cart.splice(index, 1);
    saveCart(cart);
    displayCart();
    updateCartCount();
}

async function checkout() {
    const cart = getCart();

    const customerName = document.getElementById("customerName").value.trim();
    const customerPhone = document.getElementById("customerPhone").value.trim();
    const customerAddress = document.getElementById("customerAddress").value.trim();
    const checkoutMessage = document.getElementById("checkoutMessage");

    if (cart.length === 0) {
        checkoutMessage.textContent = "Your cart is empty.";
        return;
    }

    if (!customerName || !customerPhone || !customerAddress) {
        checkoutMessage.textContent = "Please fill all customer fields.";
        return;
    }

    try {
        const response = await fetch("/checkout", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                customer_name: customerName,
                phone: customerPhone,
                address: customerAddress,
                items: cart
            })
        });

        const result = await response.json();
        checkoutMessage.textContent = result.message;

        if (result.success) {
            localStorage.removeItem("kenza_cart");
            displayCart();
            updateCartCount();

            document.getElementById("customerName").value = "";
            document.getElementById("customerPhone").value = "";
            document.getElementById("customerAddress").value = "";
        }
    } catch (error) {
        checkoutMessage.textContent = "Checkout failed.";
        console.error(error);
    }
}

function setupShopFilters() {
    const searchInput = document.getElementById("searchInput");
    const categoryFilter = document.getElementById("categoryFilter");
    const productCards = document.querySelectorAll(".product-card");

    if (!searchInput || !categoryFilter || productCards.length === 0) return;

    function filterProducts() {
        const searchValue = searchInput.value.toLowerCase().trim();
        const categoryValue = categoryFilter.value.toLowerCase();

        productCards.forEach(card => {
            const name = card.dataset.name;
            const category = card.dataset.category;

            const matchesSearch = name.includes(searchValue);
            const matchesCategory = categoryValue === "all" || category === categoryValue;

            card.style.display = (matchesSearch && matchesCategory) ? "block" : "none";
        });
    }

    searchInput.addEventListener("input", filterProducts);
    categoryFilter.addEventListener("change", filterProducts);
}

updateCartCount();
displayCart();
setupShopFilters();