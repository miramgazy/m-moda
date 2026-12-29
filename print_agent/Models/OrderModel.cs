namespace MmodaPrintAgent.Models;

public sealed class OrderItemModel
{
    public Guid Id { get; set; }
    public string ProductArticle { get; set; } = string.Empty;
    public string ProductName { get; set; } = string.Empty;
    public decimal ProductPrice { get; set; }
    public int Quantity { get; set; }
    public string SelectedColor { get; set; } = string.Empty;
    public string SelectedSize { get; set; } = string.Empty;
    public decimal TotalPrice { get; set; }
}

public sealed class OrderModel
{
    public Guid Id { get; set; }
    public string OrderNumber { get; set; } = string.Empty;
    public string CustomerName { get; set; } = string.Empty;
    public string CustomerPhone { get; set; } = string.Empty;
    public string Status { get; set; } = "new";
    public string DeliveryType { get; set; } = "mail";
    public decimal DeliveryCost { get; set; }
    public string DeliveryCity { get; set; } = string.Empty;
    public string DeliveryPostalCode { get; set; } = string.Empty;
    public string DeliveryAddress { get; set; } = string.Empty;
    public decimal ItemsTotal { get; set; }
    public decimal TotalAmount { get; set; }
    public bool IsPrinted { get; set; }
    public DateTime? PrintedAt { get; set; }
    public bool ReprintRequested { get; set; }
    public string PrintError { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public List<OrderItemModel> Items { get; set; } = new();

    public string DeliveryTypeDisplay =>
        DeliveryType.Equals("pickup", StringComparison.OrdinalIgnoreCase)
            ? "Самовывоз"
            : "Доставка";

    public static OrderModel CreateSampleOrder()
    {
        return new OrderModel
        {
            Id = Guid.NewGuid(),
            OrderNumber = "MM-TEST-0001",
            CustomerName = "Айгуль Нурланова",
            CustomerPhone = "+77015554433",
            Status = "new",
            DeliveryType = "mail",
            DeliveryCost = 1500m,
            DeliveryCity = "Алматы",
            DeliveryPostalCode = "050000",
            DeliveryAddress = "ул. Пушкина 2, магазин Medina_style",
            ItemsTotal = 57800m,
            TotalAmount = 59300m,
            CreatedAt = DateTime.Now,
            Items = new List<OrderItemModel>
            {
                new()
                {
                    ProductArticle = "MM-DR-001",
                    ProductName = "Платье миди «Амира» с поясом",
                    SelectedColor = "Изумрудный",
                    SelectedSize = "M",
                    Quantity = 1,
                    ProductPrice = 28900m,
                    TotalPrice = 28900m,
                },
                new()
                {
                    ProductArticle = "MM-DR-002",
                    ProductName = "Платье «Сафия»",
                    SelectedColor = "Молочный",
                    SelectedSize = "44",
                    Quantity = 1,
                    ProductPrice = 28900m,
                    TotalPrice = 28900m,
                },
            },
        };
    }
}
