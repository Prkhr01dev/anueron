import { FileImport } from "../../components/FileImport.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";

const { products } = strings;

export function ImportProductsPage() {
  return (
    <Page
      title={products.import}
      intro={products.importIntro}
      back={{ href: "/products", label: products.title }}
    >
      <FileImport kind="products" />
    </Page>
  );
}
