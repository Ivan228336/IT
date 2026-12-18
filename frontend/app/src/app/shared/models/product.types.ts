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

export type ProductTag = {
  id: number;
  name: string;
};

export type ProductFull = ProductShort & {
  description: string;
  file: string | null;
  moderation_status: string;
  moderation_comment: string;
  moderated_at: string | null;
  created_at: string;
  updated_at: string;
  tags: ProductTag[];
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
