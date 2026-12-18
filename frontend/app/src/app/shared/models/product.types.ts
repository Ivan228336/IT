export type ProductCategory = {
  id: number;
  name: string;
  slug: string;
  parent_id: number | null;
};

export type ProductAuthor = {
  id: number;
  username: string;
  average_rating: number;
  photo: string | null;
};

export type ProductShort = {
  id: number;
  title: string;
  price: string | number;
  image: string | null;
  category: ProductCategory;
  author: ProductAuthor;
};

export type Pagination = {
  total_items: number;
  offset: number;
  limit: number;
};

export type Paginated<T> = {
  items: T[];
  pagination: Pagination;
};
