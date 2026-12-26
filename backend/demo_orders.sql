-- Synthetic scenarios, expressed relative to a fixed demo day. No customer data.
CREATE TABLE orders (
  id TEXT PRIMARY KEY NOT NULL,
  item TEXT NOT NULL, label TEXT NOT NULL,
  cents INTEGER NOT NULL CHECK(cents > 0),
  days_since_delivery INTEGER CHECK(days_since_delivery >= 0),
  location TEXT NOT NULL, delay TEXT, eta TEXT,
  CHECK ((days_since_delivery IS NULL AND delay IS NOT NULL AND eta IS NOT NULL)
      OR (days_since_delivery IS NOT NULL AND delay IS NULL AND eta IS NULL))
);
CREATE TABLE payments (
  reference TEXT PRIMARY KEY NOT NULL,
  order_id TEXT NOT NULL REFERENCES orders(id),
  status TEXT NOT NULL CHECK(status IN ('settled','pending'))
);
INSERT INTO orders VALUES
('1042','Canvas backpack','backpack',5400,NULL,'the Mumbai sorting hub','Weather delayed delivery by a day','tomorrow by 8 pm'),
('1043','Studio headphones','headphones',8900,1,'reception',NULL,NULL),
('1044','Running shoes','shoes',4800,3,'the front desk',NULL,NULL),
('1045','USB-C docking station','dock',7000,2,'the parcel locker',NULL,NULL),
('1046','Mechanical keyboard','keyboard',10999,14,'the front desk',NULL,NULL),
('1047','Portable speaker','speaker',12950,4,'the security desk',NULL,NULL),
('1048','Travel monitor','monitor',18900,NULL,'the Pune sorting hub','A missed connection delayed delivery by a day','Friday by 6 pm'),
('1049','Laptop sleeve','sleeve',2950,5,'reception',NULL,NULL),
('1050','Wireless mouse','mouse',7001,10,'the mailroom',NULL,NULL),
('1051','Desk lamp','lamp',4200,0,'the side entrance',NULL,NULL);
INSERT INTO payments SELECT 'sale-' || id, id, 'settled' FROM orders;
INSERT INTO payments VALUES
('second-1044','1044','settled'),('second-1049','1049','settled'),('hold-1051','1051','pending');
