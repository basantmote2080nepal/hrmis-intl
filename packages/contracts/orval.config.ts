import { defineConfig } from 'orval';

export default defineConfig({
  // TanStack Query hooks + typed models for web AND mobile
  api: {
    input: { target: './openapi/openapi.json' },
    output: {
      mode: 'tags-split',
      target: './src/generated/endpoints',
      schemas: './src/generated/models',
      client: 'react-query',
      httpClient: 'axios',
      clean: true,
      prettier: true,
      override: {
        mutator: {
          path: './src/mutator/custom-instance.ts',
          name: 'customInstance',
        },
        operations: {
          // Every cursor-paginated list gets an infinite hook (cursor param)
          auth_sessions_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          documents_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          companies_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          legal_entities_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          employees_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          employee_documents_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          notifications_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          leave_requests_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
          leave_types_list: {
            query: { useInfinite: true, useInfiniteQueryParam: 'cursor' },
          },
        },
      },
    },
  },
  // Zod schemas for runtime validation (forms, boundaries)
  apiZod: {
    input: { target: './openapi/openapi.json' },
    output: {
      mode: 'tags-split',
      client: 'zod',
      target: './src/generated/zod',
      fileExtension: '.zod.ts',
      clean: true,
      prettier: true,
    },
  },
});
