import { useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { CsvImport } from "../../components/CsvImport.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { PRODUCTS_KEY } from "./queries.ts";

const { products } = strings;

export function ImportProductsPage() {
  const client = useQueryClient();
  return (
    <Page
      title={products.import}
      intro={products.importIntro}
      back={{ href: "/products", label: products.title }}
    >
      <CsvImport
        hint={products.importHint}
        rules={products.importRules}
        done={{ href: "/products", label: products.viewAll }}
        send={(body, dry_run) =>
          api("post", "/api/v1/products/import", { query: { dry_run }, body })
        }
        onImported={() => client.invalidateQueries({ queryKey: PRODUCTS_KEY })}
      />
    </Page>
  );
}
